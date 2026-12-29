import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from moodle_mcp import server


class HtmlContentTests(unittest.TestCase):
    def test_extract_html_content_collects_links_once(self):
        html = """
        <p>The notes are <a href="https://moodle.example/pluginfile.php/9/mod_forum/post/5/T1.pdf">here</a>
        and the <a href="https://example.org/full.pdf"><b>book</b> &amp; exercises</a>.</p>
        <p>Again: <a href="https://example.org/full.pdf">book</a></p>
        """

        content = server._extract_html_content(html)

        self.assertIn("The notes are", content["text"])
        self.assertEqual(
            content["links"],
            [
                {
                    "text": "here",
                    "url": "https://moodle.example/pluginfile.php/9/mod_forum/post/5/T1.pdf",
                },
                {"text": "book & exercises", "url": "https://example.org/full.pdf"},
            ],
        )


class ForumToolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        server._userid = None

    def tearDown(self):
        server._userid = None

    async def test_list_forums_keeps_only_useful_fields(self):
        async def fake_call(fn, **params):
            self.assertEqual(fn, "mod_forum_get_forums_by_courses")
            self.assertEqual(params, {"courseids": [3]})
            return [
                {
                    "id": 11,
                    "cmid": 110,
                    "course": 3,
                    "name": "Announcements",
                    "type": "news",
                    "intro": "<p>long intro</p>",
                    "numdiscussions": 4,
                    "unreadpostscount": 1,
                }
            ]

        with patch.object(server, "_call", side_effect=fake_call):
            result = await server.list_forums(course_ids=[3])

        self.assertEqual(
            result,
            [
                {
                    "id": 11,
                    "cmid": 110,
                    "course": 3,
                    "name": "Announcements",
                    "type": "news",
                    "numdiscussions": 4,
                    "unreadpostscount": 1,
                }
            ],
        )

    async def test_get_forum_discussions_returns_text_links_and_attachments(self):
        async def fake_call(fn, **params):
            self.assertEqual(fn, "mod_forum_get_forum_discussions")
            self.assertEqual(params, {"forumid": 11, "page": 0, "perpage": 20})
            return {
                "discussions": [
                    {
                        "discussion": 7,
                        "subject": "Midterm",
                        "userfullname": "Prof",
                        "created": 0,
                        "timemodified": 0,
                        "numreplies": 2,
                        "numunread": 0,
                        "pinned": False,
                        "message": '<p>Model <a href="https://x/pluginfile.php/1/a.pdf">A</a></p>',
                        "attachment": True,
                        "attachments": [
                            {
                                "filename": "model.pdf",
                                "fileurl": "https://x/webservice/pluginfile.php/1/model.pdf",
                                "filesize": 10,
                                "mimetype": "application/pdf",
                            }
                        ],
                    },
                    {"discussion": 8, "subject": "No files", "message": "<p>Hello</p>"},
                ],
                "warnings": [],
            }

        with patch.object(server, "_call", side_effect=fake_call):
            result = await server.get_forum_discussions(forum_id=11)

        first, second = result["discussions"]
        self.assertEqual(first["discussion_id"], 7)
        self.assertEqual(first["text"], "Model A")
        self.assertIsNone(first["created"])
        self.assertEqual(first["links"], [{"text": "A", "url": "https://x/pluginfile.php/1/a.pdf"}])
        self.assertEqual(
            first["attachments"],
            [
                {
                    "filename": "model.pdf",
                    "fileurl": "https://x/webservice/pluginfile.php/1/model.pdf",
                    "filesize": 10,
                }
            ],
        )
        self.assertEqual(second["attachments"], [])

    async def test_get_discussion_posts_reads_oldest_first_with_inline_files(self):
        async def fake_call(fn, **params):
            self.assertEqual(fn, "mod_forum_get_discussion_posts")
            self.assertEqual(
                params,
                {"discussionid": 7, "sortdirection": "ASC", "includeinlineattachments": True},
            )
            return {
                "courseid": 3,
                "forumid": 11,
                "posts": [
                    {
                        "id": 70,
                        "parentid": 0,
                        "subject": "Midterm",
                        "author": {"id": 1, "fullname": "Prof"},
                        "timecreated": 0,
                        "message": "<p>Attached</p>",
                        "attachments": [
                            {"filename": "sol.pdf", "url": "https://x/pluginfile.php/2/sol.pdf", "filesize": 5}
                        ],
                        "messageinlinefiles": [
                            {"filename": "img.png", "url": "https://x/pluginfile.php/2/img.png", "filesize": 1}
                        ],
                    }
                ],
                "warnings": [],
            }

        with patch.object(server, "_call", side_effect=fake_call):
            result = await server.get_discussion_posts(discussion_id=7)

        post = result["posts"][0]
        self.assertEqual((result["forum_id"], result["course_id"]), (11, 3))
        self.assertEqual(post["author"], "Prof")
        self.assertEqual(post["text"], "Attached")
        self.assertEqual(post["attachments"][0]["fileurl"], "https://x/pluginfile.php/2/sol.pdf")
        self.assertEqual(post["inline_files"][0]["filename"], "img.png")

    async def test_get_notifications_uses_my_userid_and_newest_first(self):
        calls = []

        async def fake_call(fn, **params):
            calls.append((fn, params))
            if fn == "core_webservice_get_site_info":
                return {"userid": 42}
            if fn == "message_popup_get_popup_notifications":
                return {
                    "unreadcount": 1,
                    "notifications": [
                        {
                            "id": 5,
                            "subject": "New post",
                            "component": "mod_forum",
                            "eventtype": "posts",
                            "contexturl": "https://x/mod/forum/discuss.php?d=7",
                            "timecreated": 0,
                            "read": False,
                            "fullmessagehtml": '<p>See <a href="https://x/a.pdf">a.pdf</a></p>',
                            "userprivatekey": "never-forward",
                        }
                    ],
                }
            raise AssertionError(f"Unexpected Moodle call: {fn}")

        with patch.object(server, "_call", side_effect=fake_call):
            result = await server.get_notifications(limit=5)

        self.assertEqual(
            calls[1],
            (
                "message_popup_get_popup_notifications",
                {"useridto": 42, "newestfirst": True, "limit": 5, "offset": 0},
            ),
        )
        notification = result["notifications"][0]
        self.assertEqual(result["unreadcount"], 1)
        self.assertEqual(notification["url"], "https://x/mod/forum/discuss.php?d=7")
        self.assertEqual(notification["links"], [{"text": "a.pdf", "url": "https://x/a.pdf"}])
        self.assertNotIn("never-forward", repr(result))


if __name__ == "__main__":
    unittest.main()
