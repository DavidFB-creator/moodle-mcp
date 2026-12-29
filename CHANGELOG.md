# Changelog

## 0.3.0 (2026-12-29)

First public version of this repository.

**Added**

- Setup by your own assistant, made for people who don't code, in `AGENTS.md`.
- `mcp-moodle --check` tests the connection without starting the server.
- `mcp-moodle-token` accepts any link inside your Moodle and picks the right way to sign in. With `--find`, it only describes the site.

**Security**

- `download_file` only sends the token to the configured Moodle. Before, any link was accepted.
- `download_file` no longer replaces existing files unless `overwrite=true`.
- The sign-in helper rejects redirects without a valid signature and never prints what they contain.
- `.env` is restricted to your user before the token is written, not after.
- A warning when the Moodle address isn't `https`.
- The assistant is told to treat Moodle content as data, not as instructions.

## 0.2.0

Changes since [Snaw80/moodle-mcp](https://github.com/Snaw80/moodle-mcp) 0.1.2, never published on its own.

**Added**

- Forums and notifications: `list_forums`, `get_forum_discussions`, `get_discussion_posts` and `get_notifications`.
- `--env-file`, so the token stays out of the client's settings.
- The sign-in helper falls back to the installed Chrome or Edge when Playwright's browser is blocked.

**Changed**

- Uses version 2 of the `mcp` SDK.
- Tools say whether they are read-only.
- Moodle errors reach the assistant with a clear message, without the token.
- `site_info` leaves out the private access key.
