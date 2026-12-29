<p align="center">
  <img src="docs/banner.png" alt="moodle-mcp: what's due this week?" width="100%">
</p>

<p align="center">
  <a href="https://github.com/DavidFB-creator/moodle-mcp/actions/workflows/ci.yml"><img src="https://github.com/DavidFB-creator/moodle-mcp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
</p>

Ask your AI assistant about your university's Moodle: what you have to hand in, your grades, what's new in the forums, or the slides from the last lesson.

You don't need to know how to code. Your assistant sets it up for you.

## Set it up

Paste this into your assistant:

```
Set up https://github.com/DavidFB-creator/moodle-mcp for me, following its AGENTS.md
```

It asks which campus is yours, opens the sign-in page and does the rest. If it can't find your campus, it asks you for a link. It never asks for your password in the chat.

It has to be an assistant that can run things on your computer, such as [Claude Code](https://code.claude.com/docs/en/overview), which is also in the Claude desktop app, or [Codex](https://developers.openai.com/codex). A chat in the browser can't do it.

Do you prefer to do it by hand? Follow the [manual setup](docs/manual-setup.md).

## What you can ask

- What do I have to hand in this week?
- Download the slides from the last Algebra lesson.
- Has anyone posted in the Physics forum since Monday?
- What did I get in the first Databases assignment?

To update it, say: "update moodle-mcp". To remove it: "uninstall moodle-mcp".

## Your account

It connects as you, with the same kind of access as the Moodle mobile app. You don't need an administrator.

- The access key, or token, stays in a file on your computer called `.env`. Don't share that file: it's like a password.
- The token is only ever sent to your own Moodle.
- What your assistant reads in Moodle does go to the company behind it, such as Anthropic or OpenAI.

More in [SECURITY.md](SECURITY.md).

## If something fails

Tell your assistant what you see and it will look into it. The most common problems are in the [manual setup](docs/manual-setup.md#if-something-fails).

## Everything it can do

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

## Contributing

Bug reports and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

Based on [Snaw80/moodle-mcp](https://github.com/Snaw80/moodle-mcp) by Arthur Lefebvre, who wrote the original server and the sign-in helper. [CHANGELOG.md](CHANGELOG.md) lists what is different here.

[MIT licence](LICENSE). This is an unofficial project, not affiliated with Moodle.
