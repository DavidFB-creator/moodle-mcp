# Add it to your client

Replace `/path/to/moodle-mcp` with the full path of your copy. On Windows, the launcher is `C:\path\to\moodle-mcp\.venv\Scripts\mcp-moodle.exe`.

The token stays in `.env`: your client's settings only hold the path to that file. Restart the client afterwards.

## Claude Code

```
claude mcp add moodle --scope user -- "/path/to/moodle-mcp/.venv/bin/mcp-moodle" --env-file "/path/to/moodle-mcp/.env"
```

`--scope user` makes it available in all your projects. Check it with `claude mcp list`.

## Codex

```
codex mcp add moodle -- "/path/to/moodle-mcp/.venv/bin/mcp-moodle" --env-file "/path/to/moodle-mcp/.env"
```

Check it with `codex mcp list`.

## Claude Desktop, Cursor and others

Most clients take this block in their MCP settings. Keep any servers that are already there.

```json
{
  "mcpServers": {
    "moodle": {
      "command": "/path/to/moodle-mcp/.venv/bin/mcp-moodle",
      "args": ["--env-file", "/path/to/moodle-mcp/.env"]
    }
  }
}
```

In JSON, Windows paths need double backslashes: `C:\\path\\to\\moodle-mcp`.

- **Claude Desktop**: Settings → Developer → Edit Config opens the file.
- **Cursor**: `~/.cursor/mcp.json`.
- **Any other client**: look for "stdio MCP server" in its documentation. Some use a different name for `mcpServers`.
