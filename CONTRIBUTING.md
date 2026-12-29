# Contributing

Bug reports, ideas and pull requests are welcome.

## Reporting a bug

[Open an issue](https://github.com/DavidFB-creator/moodle-mcp/issues/new/choose) with your Moodle version, your client and the error. Remove your token, names and course details first. For security problems, follow [SECURITY.md](SECURITY.md) instead.

## Changing the code

```
git clone https://github.com/DavidFB-creator/moodle-mcp.git
cd moodle-mcp
python -m venv .venv
.venv/bin/python -m pip install -e ".[token]"
.venv/bin/python -m unittest discover -s tests
```

On Windows, use `.venv\Scripts\python` instead of `.venv/bin/python`.

The tests fake Moodle, so you don't need an account to run them. Before you open a pull request:

- Add a test for what you change.
- Keep the token out of logs, errors and results.
- Use `moodle.example` and made-up names, never real data.
- If you add or change a tool, update the table in the README.
- Add a line to [CHANGELOG.md](CHANGELOG.md).

For a big change, open an issue first so we can agree on it.
