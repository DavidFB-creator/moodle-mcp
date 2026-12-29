# Manual setup

The easy way is to [let your assistant do it](../README.md#set-it-up). To do it yourself, you need [Python](https://www.python.org/downloads/) 3.11 or newer.

Download the code to a folder you will keep, because the server runs from there:

```
git clone https://github.com/DavidFB-creator/moodle-mcp.git
cd moodle-mcp
```

Without Git, [download the ZIP](https://github.com/DavidFB-creator/moodle-mcp/archive/refs/heads/main.zip) and extract it.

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

Then [add it to your client](clients.md).

## Update

```
git pull
```

Then run the `pip install` command again and restart your client. Your `.env` stays as it is.

## If something fails

| You see | Try |
| --- | --- |
| `invalidtoken` | The token expired. Run `mcp-moodle-token` again |
| `accessexception`, or no token after signing in | Your site may have mobile app access turned off. Only its administrators can enable it |
| `non-JSON response` | The address may be wrong. Check it with `mcp-moodle-token <link> --find` |
| The browser doesn't open | Add `--method manual-mobile` and paste the final link by hand |
