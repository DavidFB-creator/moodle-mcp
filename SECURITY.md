# Security

## Reporting a problem

Please don't open a public issue. [Report it privately](https://github.com/DavidFB-creator/moodle-mcp/security/advisories/new) with the steps to reproduce it, and leave out your real token. Fixes go into the latest version.

## How the token is handled

- The sign-in helper saves it in `.env`, which Git ignores. On macOS and Linux only your user can read that file.
- It is sent only to the address in `MOODLE_URL`. `download_file` refuses links to any other site.
- It is kept out of logs, error messages and tool results.
- With an address that isn't `https`, it travels unencrypted. The server warns you when that happens.

If your token leaks, reset it in Moodle under Preferences → Security keys. If your site doesn't show that page, ask its administrators.

## What to keep in mind

- What the assistant reads, including grades and other people's forum posts, is sent to the AI provider you use.
- Forum posts and course pages are written by other people and may contain text meant to trick an assistant. The server tells it to treat them as data, but that is no guarantee. Review what it does before you approve it.
- `download_file` can write anywhere your user can. It never replaces an existing file unless `overwrite=true`.
- `get_quiz_qcm_content` with `start_if_needed=true` starts a real quiz attempt.
