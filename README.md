<p align="center">
  <img src="docs/banner.png" alt="moodle-mcp: what's due this week?" width="100%">
</p>

<p align="center">
  <a href="https://github.com/DavidFB-creator/moodle-mcp/actions/workflows/ci.yml"><img src="https://github.com/DavidFB-creator/moodle-mcp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
</p>

Connect your AI assistant to your university's Moodle. Ask about deadlines, grades, forums and course files in plain language, from Claude Code, Claude Desktop, Codex, Cursor or any other [MCP](https://modelcontextprotocol.io) client.

It signs in as you, with the same token the Moodle mobile app uses. You don't need an administrator.

## Let your agent set it up

```
git clone https://github.com/DavidFB-creator/moodle-mcp.git
cd moodle-mcp
```

Open your coding agent in that folder and tell it:

> Set up this repository for me.

It installs everything and asks which campus you want to connect. If it can't find yours, it asks for a link. Then you sign in, and it tests the connection and adds the server to your apps. It never asks for your password in the chat.

The steps it follows are in [AGENTS.md](AGENTS.md).

## Set it up yourself

You need [Python](https://www.python.org/downloads/) 3.11 or newer.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[token]"
.venv\Scripts\mcp-moodle-token https://moodle.example.org
.venv\Scripts\mcp-moodle --env-file .env --check
```

**macOS and Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[token]"
.venv/bin/mcp-moodle-token https://moodle.example.org
.venv/bin/mcp-moodle --env-file .env --check
```

Use the address of your own Moodle, or any link in it. The third command opens a browser: sign in as usual, single sign-on included, and the token is saved to `.env`. If your site has no browser sign-in, it asks for your username and password in the terminal. The last one should answer `OK: connected to …`.

Then [add it to your client](docs/clients.md).

## What you can ask

- What do I have to hand in this week?
- Download the slides from the last Algebra lesson.
- Has anyone posted in the Physics forum since Monday?
- What did I get in the first Databases assignment?

## Tools

| Tool | What it does |
| --- | --- |
| `site_info` | Your site and user. Good for testing the token |
| `list_my_courses` | Courses you are enrolled in |
| `get_course_contents` | Sections, activities and files of a course |
| `search_courses` | Searches the course catalogue |
| `list_assignments` | Assignments of some courses, or all of them |
| `list_quizzes` | Quizzes of some courses, or all of them |
| `get_quiz_qcm_content` | Questions of a quiz attempt that is already open |
| `upcoming_events` | Upcoming deadlines and sessions |
| `get_user_grades` | Your grades in a course |
| `list_forums` | Forums of a course, announcements included |
| `get_forum_discussions` | Discussions of a forum, with links and attachments |
| `get_discussion_posts` | Every post of a discussion |
| `get_notifications` | Your notifications, without marking them as read |
| `download_file` | Saves a Moodle file to your computer |

`get_quiz_qcm_content` can also start an attempt, but only with `start_if_needed=true`. That uses up a real attempt, so the assistant is told to ask you first. Follow your university's rules on AI in graded work.

## Your token

The token gives access to your Moodle account, so treat it like a password.

- It is stored only in `.env`, which Git ignores.
- It is sent only to your own Moodle. Downloads from any other site are refused.
- What your assistant reads from Moodle does go to the AI provider you use.

More in [SECURITY.md](SECURITY.md).

## If something fails

| You see | Try |
| --- | --- |
| `invalidtoken` | The token expired. Run `mcp-moodle-token` again |
| `accessexception`, or no token after signing in | Your site may have mobile app access turned off. Only its administrators can enable it |
| `non-JSON response` | The address may be wrong. Check it with `mcp-moodle-token <link> --find` |
| The browser doesn't open | Add `--method manual-mobile` and paste the final link by hand |

## Contributing

Bug reports and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

Based on [Snaw80/moodle-mcp](https://github.com/Snaw80/moodle-mcp) by Arthur Lefebvre, who wrote the original server and the sign-in helper. [CHANGELOG.md](CHANGELOG.md) lists what is different here.

[MIT licence](LICENSE). This is an unofficial project, not affiliated with Moodle.
