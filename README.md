# har-inspect-mcp: debug web requests from your AI assistant

**har-inspect-mcp is an MCP server that lets Claude, Cursor and other AI assistants read a HAR file saved from Chrome, Firefox or Edge DevTools and explain why a page is slow or broken.**

```bash
pip install git+https://github.com/NHTanvir/har-inspect-mcp
claude mcp add har-inspect -- har-inspect-mcp
```

Then ask: *"Why is this page slow? See ./page.har"*

No dependencies, no API key, Python 3.10 or later. Works with Claude Code, Claude Desktop, Cursor and any other MCP client that runs stdio servers.

## Tools

| Tool | What it does |
|---|---|
| `har_summary` | Summarize a page load: requests, size, hosts and status codes. |
| `slow_requests` | List the slowest requests. |
| `large_responses` | List the largest responses. |
| `failed_requests` | List requests that failed: blocked, or status 400 and above. |
| `repeated_requests` | Find identical requests that were sent more than once. |

## Other MCP clients

```json
{ "mcpServers": { "har-inspect": { "command": "har-inspect-mcp" } } }
```

## FAQ

### Does it change anything?

No. It only reads the file you name. Query strings, headers, cookies and bodies are left out of the results, because they often hold secrets.

### What are its limits?

Requests that differ only in their query string count as repeated. URL paths are shown, so check them before sharing results.

## Develop

```bash
python -m unittest discover -s tests
```

MIT licensed. Early release (0.1.0): bug reports are welcome.

