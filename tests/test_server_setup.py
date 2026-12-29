import logging
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from moodle_mcp import server


class ToolRegistrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_tools_are_registered_with_annotations(self):
        tools = {tool.name: tool for tool in await server.mcp.list_tools()}

        self.assertEqual(
            set(tools),
            {
                "site_info",
                "list_my_courses",
                "get_course_contents",
                "search_courses",
                "list_assignments",
                "list_quizzes",
                "get_quiz_qcm_content",
                "upcoming_events",
                "get_user_grades",
                "list_forums",
                "get_forum_discussions",
                "get_discussion_posts",
                "get_notifications",
                "download_file",
            },
        )
        writers = {"get_quiz_qcm_content", "download_file"}
        for name, tool in tools.items():
            with self.subTest(tool=name):
                self.assertEqual(tool.annotations.read_only_hint, name not in writers)


class UserIdCacheTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        server._userid = None

    def tearDown(self):
        server._userid = None

    async def test_site_info_is_fetched_once_across_tools(self):
        calls = []

        async def fake_call(fn, **params):
            calls.append((fn, params))
            if fn == "core_webservice_get_site_info":
                return {"userid": 42}
            if fn == "core_enrol_get_users_courses":
                return [{"id": 3, "shortname": "ALG", "fullname": "Algebra"}]
            if fn == "gradereport_user_get_grade_items":
                return {"usergrades": []}
            raise AssertionError(f"Unexpected Moodle call: {fn}")

        with patch.object(server, "_call", side_effect=fake_call):
            courses = await server.list_my_courses()
            await server.get_user_grades(course_id=3)

        self.assertEqual(courses[0]["id"], 3)
        self.assertEqual(
            calls,
            [
                ("core_webservice_get_site_info", {}),
                ("core_enrol_get_users_courses", {"userid": 42}),
                ("gradereport_user_get_grade_items", {"courseid": 3, "userid": 42}),
            ],
        )


class ErrorReportingTests(unittest.IsolatedAsyncioTestCase):
    """Failures must surface as ToolError (so the model sees them) without the token."""

    def setUp(self):
        self.env = patch.dict(
            os.environ,
            {"MOODLE_URL": "https://moodle.example", "MOODLE_TOKEN": "s3cret-token"},
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        server._http_client = None

    def _serve(self, handler):
        server._http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))

    async def test_moodle_exception_becomes_tool_error_with_message(self):
        self._serve(
            lambda request: httpx.Response(
                200,
                json={
                    "exception": "moodle_exception",
                    "message": "Access control exception",
                    "errorcode": "accessexception",
                },
            )
        )

        with self.assertRaises(server.ToolError) as ctx:
            await server.site_info()

        self.assertIn("Access control exception", str(ctx.exception))

    async def test_non_json_response_is_explained(self):
        self._serve(lambda request: httpx.Response(200, text="<html>Maintenance</html>"))

        with self.assertRaises(server.MoodleError) as ctx:
            await server.site_info()

        self.assertIn("non-JSON", str(ctx.exception))

    async def test_download_errors_never_include_the_token(self):
        def unreachable(request):
            raise httpx.ConnectError(f"cannot reach {request.url}", request=request)

        file_url = "https://moodle.example/pluginfile.php/1/mod_resource/content/0/a.pdf"
        for handler in (lambda request: httpx.Response(403), unreachable):
            self._serve(handler)
            with self.subTest(handler=handler), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(server.MoodleError) as ctx:
                    await server.download_file(file_url, str(Path(tmp) / "a.pdf"))

                self.assertNotIn("s3cret-token", str(ctx.exception))
                self.assertIsNone(ctx.exception.__cause__)
                self.assertIn(file_url, str(ctx.exception))

    async def test_download_only_overwrites_when_asked(self):
        self._serve(lambda request: httpx.Response(200, content=b"new"))
        url = "https://moodle.example/pluginfile.php/1/a.pdf"
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "a.pdf"
            dest.write_bytes(b"old")
            with self.assertRaises(server.ToolError):
                await server.download_file(url, str(dest))
            self.assertEqual(dest.read_bytes(), b"old")

            await server.download_file(url, str(dest), overwrite=True)
            self.assertEqual(dest.read_bytes(), b"new")

    async def test_download_never_sends_the_token_to_another_site(self):
        def handler(request):
            raise AssertionError(f"Unexpected request: {request.url}")

        self._serve(handler)
        os.environ["MOODLE_URL"] = "https://moodle.example/campus"
        for file_url in (
            "https://evil.example/campus/pluginfile.php/1/a.pdf",
            "https://moodle.example.evil.example/campus/pluginfile.php/1/a.pdf",
            "https://moodle.example@evil.example/campus/pluginfile.php/1/a.pdf",
            "https://moodle.example:8443/campus/pluginfile.php/1/a.pdf",
            "http://moodle.example/campus/pluginfile.php/1/a.pdf",
            "https://moodle.example/campus-evil/pluginfile.php/1/a.pdf",
        ):
            with self.subTest(file_url=file_url), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(server.MoodleError) as ctx:
                    await server.download_file(file_url, str(Path(tmp) / "a.pdf"))

                self.assertNotIn("s3cret-token", str(ctx.exception))

    def test_request_urls_are_not_logged(self):
        # httpx logs "HTTP Request: GET <url with ?token=...>" at INFO.
        # (assertNoLogs can't check this: it lowers the logger level itself.)
        self.assertFalse(logging.getLogger("httpx").isEnabledFor(logging.INFO))

    async def test_download_writes_file_and_sends_token(self):
        seen = []

        def handler(request):
            seen.append(request.url)
            return httpx.Response(200, content=b"%PDF-1.7")

        self._serve(handler)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "sub" / "a.pdf"
            result = await server.download_file(
                "https://moodle.example/pluginfile.php/1/a.pdf", str(dest)
            )
            self.assertEqual(dest.read_bytes(), b"%PDF-1.7")

        self.assertEqual(result["bytes"], 8)
        self.assertEqual(seen[0].path, "/webservice/pluginfile.php/1/a.pdf")
        self.assertEqual(seen[0].params["token"], "s3cret-token")


class SiteInfoTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        server._userid = None

    def tearDown(self):
        server._userid = None

    async def test_site_info_drops_private_key_and_function_list(self):
        calls = []

        async def fake_call(fn, **params):
            calls.append(fn)
            if fn == "core_webservice_get_site_info":
                return {
                    "sitename": "Campus",
                    "siteurl": "https://moodle.example",
                    "userid": 42,
                    "username": "tester",
                    "fullname": "Test User",
                    "release": "5.1",
                    "userprivateaccesskey": "private-key",
                    "functions": [{"name": "a", "version": "1"}, {"name": "b", "version": "1"}],
                    "advancedfeatures": [{"name": "messaging", "value": 1}],
                }
            if fn == "core_enrol_get_users_courses":
                return []
            raise AssertionError(f"Unexpected Moodle call: {fn}")

        with patch.object(server, "_call", side_effect=fake_call):
            info = await server.site_info()
            await server.list_my_courses()

        self.assertEqual(
            info,
            {
                "sitename": "Campus",
                "siteurl": "https://moodle.example",
                "userid": 42,
                "username": "tester",
                "fullname": "Test User",
                "release": "5.1",
                "allowed_ws_functions": 2,
            },
        )
        self.assertNotIn("private-key", repr(info))
        # list_my_courses reuses the userid that site_info already fetched.
        self.assertEqual(calls, ["core_webservice_get_site_info", "core_enrol_get_users_courses"])


class CheckTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        server._userid = None

    def tearDown(self):
        server._userid = None

    async def test_check_describes_the_connection(self):
        async def fake_call(fn, **params):
            if fn == "core_webservice_get_site_info":
                return {
                    "sitename": "Campus",
                    "release": "5.1",
                    "userid": 42,
                    "fullname": "Test User",
                }
            return [{"id": 3}, {"id": 4}]

        with patch.object(server, "_call", side_effect=fake_call):
            result = await server._check()

        self.assertEqual(
            result, "OK: connected to Campus (Moodle 5.1) as Test User, 2 courses."
        )

    async def test_check_exits_with_the_moodle_error(self):
        error = server.MoodleError("Moodle error: Invalid token (invalidtoken)")
        with patch.object(server, "_call", side_effect=error):
            with self.assertRaises(SystemExit) as ctx:
                await server._check()

        self.assertIn("invalidtoken", str(ctx.exception))


class InsecureUrlTests(unittest.TestCase):
    def test_only_remote_http_is_insecure(self):
        self.assertTrue(server.is_insecure_url("http://moodle.example"))
        self.assertFalse(server.is_insecure_url("https://moodle.example"))
        self.assertFalse(server.is_insecure_url("http://localhost:8080"))


class PrepareTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ)
        self.env.start()
        os.environ.pop("MOODLE_URL", None)
        os.environ.pop("MOODLE_TOKEN", None)

    def tearDown(self):
        self.env.stop()

    def _write_env(self, directory: str, body: str) -> Path:
        path = Path(directory) / ".env"
        path.write_text(body)
        return path

    def test_env_file_provides_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = self._write_env(
                tmp, "MOODLE_URL=https://moodle.example/\nMOODLE_TOKEN=abc\n"
            )
            server._prepare(["--env-file", str(env_file)])

        self.assertEqual(server._config(), ("https://moodle.example", "abc"))

    def test_real_env_vars_win_over_env_file(self):
        os.environ["MOODLE_TOKEN"] = "from-env"
        with tempfile.TemporaryDirectory() as tmp:
            env_file = self._write_env(
                tmp, "MOODLE_URL=https://moodle.example\nMOODLE_TOKEN=from-file\n"
            )
            server._prepare(["--env-file", str(env_file)])

        self.assertEqual(server._config()[1], "from-env")

    def test_missing_config_exits_with_message(self):
        with self.assertRaises(SystemExit) as ctx:
            server._prepare([])

        self.assertIn("MOODLE_URL", str(ctx.exception))

    def test_missing_env_file_exits_with_message(self):
        with self.assertRaises(SystemExit) as ctx:
            server._prepare(["--env-file", "does-not-exist.env"])

        self.assertIn("--env-file not found", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
