# Instructions for coding agents

This repository is an MCP server that gives an AI assistant access to the user's own Moodle account.

## Setting it up for the user

When the user asks you to set up, install or configure this repository, interview them briefly and do everything else yourself. Speak their language and use short, plain sentences: many are students, not developers.

**Rules**

- Ask one question at a time, only what you can't find out yourself. If your client can show questions with options, use that.
- Never ask for the user's password or token in the chat, and never read or print `.env`. The sign-in happens in a browser window, and the helper writes the file.
- Run everything from the repository root. Use absolute paths when you register the server.
- If a step fails, fix the cause before you go on.

Paths below are for macOS and Linux. On Windows, use `.venv\Scripts\` instead of `.venv/bin/`, and the launcher is `mcp-moodle.exe`.

### 1. Install

Check that Python is 3.11 or newer (`python3 --version`, or `python --version` on Windows). Then:

```
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[token]"
```

If Python is missing or too old but `uv` is there, use `uv venv --python 3.13 .venv` and `uv pip install --python .venv -e ".[token]"`. If neither is, offer to install Python and wait for a yes.

If `.env` already exists, run the check in step 5. If it passes, skip to step 6.

### 2. Which campus?

Ask: **"Which university or school's virtual campus do you want to connect?"** They can answer with a name or a link.

- **A link**: any page of their campus will do. Check it with the command below.
- **A name**: search the web for that institution's Moodle and check the address you find. Prefer addresses on the institution's own domain.

```
.venv/bin/mcp-moodle-token <link> --find
```

It prints the site's name, its real address, whether mobile app access is on, and how to sign in. It doesn't need an account.

If you can't find it, or `--find` says there is no Moodle there, ask for the link: **"I can't find it. Can you open your virtual campus in the browser and paste the link here?"** If that link fails too, their campus may not be a Moodle. Tell them, and stop if they confirm it.

Some institutions have more than one Moodle, for example one per faculty or per year. If you find several, show them and let the user choose.

### 3. Confirm before signing in

Show the name and address, and ask: **"Is this your campus?"** Don't open the sign-in until they say yes: they are about to type their password there.

If mobile app access is `off`, the site won't give out a token. Only its administrators can turn it on, so tell the user and stop.

### 4. Sign in

What to do depends on the `Sign-in` line from step 2.

**`browser`**: tell the user that a window is about to open, that they should sign in as usual, and that it closes by itself. Then run:

```
.venv/bin/mcp-moodle-token <address>
```

It waits up to 5 minutes, so run it in the background or with a timeout of at least 10 minutes. The first run may download a browser of about 150 MB.

**`username and password`**: the helper asks for them with hidden input, so the user has to run it in their own terminal, not you. Give them the full command, with absolute paths for the program and for `.env`:

```
/path/to/moodle-mcp/.venv/bin/mcp-moodle-token <address> --env-file /path/to/moodle-mcp/.env
```

If the browser window doesn't work, have them run that same command with `--method manual-mobile`. They sign in with their normal browser and paste the final `moodlemobile://` link into the terminal, not into the chat.

### 5. Check the connection

```
.venv/bin/mcp-moodle --env-file .env --check
```

Go on only when it prints `OK: connected to …`. If it fails:

- `invalidtoken`: repeat step 4.
- `non-JSON response` or an HTTP error: the address is probably wrong. Repeat step 2.
- `accessexception`: the site doesn't allow this kind of access. Only its administrators can change that, so tell the user and stop.

### 6. Where do they want to use it?

Look for other MCP clients on the computer, such as Claude Code, Claude Desktop, Codex or Cursor. If there are any besides the one you are running in, ask: **"Do you want it only here, or also in …?"** If there are none, don't ask.

Register it following [docs/clients.md](docs/clients.md). If a server called `moodle` is already registered, ask before you replace it.

### 7. Finish

Tell the user that it works and how many courses it found. Explain that they need to restart the client or open a new session to see the tools, and suggest a first question, such as "what do I have to hand in this week?".

## Working on the code

- `src/moodle_mcp/server.py`: the server and its tools.
- `src/moodle_mcp/get_token.py`: the sign-in helper.
- `tests/`: `unittest`, with Moodle faked. No network and no account needed.

```
.venv/bin/python -m unittest discover -s tests
```

- The token must never reach a log, an error message, a tool result or another site. Tests cover this: keep them passing.
- Tools that change something in Moodle need an explicit argument and must say so in their description.
- Never put real names, courses, addresses or tokens in tests, issues or commits. Use `moodle.example`.
