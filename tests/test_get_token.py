import base64
import contextlib
import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from moodle_mcp import get_token


class PayloadTests(unittest.TestCase):
    def test_decode_payload_and_verify_signature(self):
        base, passport = "https://moodle.example", "abc123"
        signature = hashlib.md5(f"{base}{passport}".encode()).hexdigest()
        b64 = base64.b64encode(f"{signature}:::the-token:::private".encode()).decode()

        decoded_signature, token = get_token._decode_payload(b64)

        self.assertEqual(token, "the-token")
        self.assertTrue(get_token._verify_signature(decoded_signature, base, passport))
        self.assertFalse(get_token._verify_signature(decoded_signature, base, "other"))

    def test_mask_hides_the_middle(self):
        self.assertEqual(get_token.mask("abcdefghijkl"), "abcd…ijkl (12 chars)")
        self.assertEqual(get_token.mask("short"), "*****")


class WriteEnvTests(unittest.TestCase):
    def test_write_env_replaces_moodle_keys_and_keeps_the_rest(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("OTHER=1\nMOODLE_TOKEN=old\nMOODLE_URL=https://old\n")

            with contextlib.redirect_stderr(io.StringIO()):
                get_token.write_env(env_file, "https://moodle.example", "new-token")

            self.assertEqual(
                env_file.read_text().splitlines(),
                ["OTHER=1", "MOODLE_URL=https://moodle.example", "MOODLE_TOKEN=new-token"],
            )


class LaunchBrowserTests(unittest.TestCase):
    class FakePlaywrightError(Exception):
        pass

    def _playwright(self, working_channels):
        launches = []

        def launch(headless, channel=None):
            launches.append(channel)
            if channel not in working_channels:
                raise self.FakePlaywrightError("BrowserType.launch: spawn UNKNOWN\nCall log: ...")
            return f"browser:{channel}"

        p = type("P", (), {})()
        p.chromium = type("C", (), {"launch": staticmethod(launch)})()
        return p, launches

    def test_falls_back_to_chrome_when_bundled_chromium_is_blocked(self):
        p, launches = self._playwright(working_channels={"chrome"})

        with contextlib.redirect_stderr(io.StringIO()) as err:
            browser = get_token._launch_browser(p, self.FakePlaywrightError)

        self.assertEqual(browser, "browser:chrome")
        self.assertEqual(launches, [None, "chrome"])
        self.assertIn("spawn UNKNOWN", err.getvalue())
        self.assertNotIn("Call log", err.getvalue())

    def test_installs_chromium_only_when_nothing_starts(self):
        p, launches = self._playwright(working_channels=set())

        with (
            patch.object(get_token, "_ensure_playwright_chromium", return_value=False) as install,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            browser = get_token._launch_browser(p, self.FakePlaywrightError)

        self.assertIsNone(browser)
        self.assertEqual(launches, [None, "chrome", "msedge"])
        install.assert_called_once()


class MainTests(unittest.TestCase):
    def test_stdout_mode_prints_only_the_token(self):
        out, err = io.StringIO(), io.StringIO()
        argv = ["mcp-moodle-token", "https://moodle.example/", "--method", "mobile", "--stdout"]

        with (
            patch.object(sys, "argv", argv),
            patch.object(get_token, "method_mobile", return_value="the-token") as mobile,
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = get_token.main()

        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), "the-token\n")
        mobile.assert_called_once_with("https://moodle.example")

    def test_env_mode_never_prints_the_full_token(self):
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            argv = [
                "mcp-moodle-token",
                "https://moodle.example",
                "--method",
                "mobile",
                "--env-file",
                str(env_file),
            ]
            with (
                patch.object(sys, "argv", argv),
                patch.object(get_token, "method_mobile", return_value="the-secret-token"),
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(err),
            ):
                code = get_token.main()

            self.assertIn("MOODLE_TOKEN=the-secret-token", env_file.read_text())

        self.assertEqual(code, 0)
        self.assertNotIn("the-secret-token", out.getvalue() + err.getvalue())
        self.assertIn("--env-file", err.getvalue())


if __name__ == "__main__":
    unittest.main()
