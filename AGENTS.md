# Instructions for coding agents

This repository is an MCP server that gives an AI assistant access to the user's own Moodle account.

## Setting it up for the user

When the user asks you to set up, install or configure this repository, do all of the steps below yourself. Speak the user's language and keep them posted in short, plain sentences: many are students, not developers.

**Rules**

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

### 2. Ask for the Moodle address

If `.env` already exists, go to step 4 and only come back if the check fails.

Ask which Moodle they use. Any link they paste will do: the address is the part before `/login`, `/my`, `/course` and so on. Keep a subfolder if there is one, as in `https://example.edu/moodle`.

### 3. Get the token

Tell the user that a browser window is about to open, that they should sign in to Moodle as usual, and that it closes by itself. Then run:

```
.venv/bin/mcp-moodle-token https://moodle.example.org
```

It waits up to 5 minutes, so run it in the background or with a timeout of at least 10 minutes. The first run may download a browser of about 150 MB.

If it doesn't work, have the user run one of these in their own terminal, because they ask for hidden input:

- `mcp-moodle-token <address> --method manual-mobile`: sign in with their normal browser and paste the final `moodlemobile://` link.
- `mcp-moodle-token <address> --method local --user <username>`: for sites with their own username and password, without single sign-on.

### 4. Check the connection

```
.venv/bin/mcp-moodle --env-file .env --check
```

Go on only when it prints `OK: connected to …`. If it fails:

- `invalidtoken`: repeat step 3.
- `non-JSON response` or an HTTP error: the address is probably wrong. Repeat step 2.
- `accessexception`: the site doesn't allow mobile app access. Only its administrators can change that, so tell the user and stop.

### 5. Register the server

Register it in the client you are running in, following [docs/clients.md](docs/clients.md). If the user wants it in others too, do those as well. If a server called `moodle` is already registered, ask before you replace it.

### 6. Finish

Tell the user that it works, that they need to restart the client or open a new session to see the tools, and suggest a first question, such as "what do I have to hand in this week?".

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
