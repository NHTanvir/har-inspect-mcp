"""HAR file MCP server."""

import inspect
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
TYPES = {"string": str, "integer": int}
TOOLS = {}


def tool(description, **arguments):
    """Register a function as a tool; arguments maps names to descriptions."""

    def decorator(func):
        parameters = inspect.signature(func).parameters
        properties = {
            name: {"type": "integer" if param.annotation is int else "string",
                   "description": arguments[name]}
            for name, param in parameters.items()
        }
        required = [name for name, param in parameters.items()
                    if param.default is param.empty]
        TOOLS[func.__name__] = {
            "func": func,
            "info": {
                "name": func.__name__,
                "description": description,
                "inputSchema": {"type": "object", "properties": properties,
                                "required": required},
                "annotations": {"readOnlyHint": True},
            },
        }
        return func

    return decorator


def check_arguments(schema, arguments):
    for name in schema["required"]:
        if name not in arguments:
            raise ValueError(f"Missing argument: {name}")
    for name, value in arguments.items():
        if name not in schema["properties"]:
            raise ValueError(f"Unknown argument: {name}")
        kind = schema["properties"][name]["type"]
        if isinstance(value, bool) or not isinstance(value, TYPES[kind]):
            raise ValueError(f"Argument {name} must be of type {kind}")


def call_tool(params):
    entry = TOOLS[params["name"]]
    arguments = params.get("arguments") or {}
    try:
        check_arguments(entry["info"]["inputSchema"], arguments)
        text, failed = json.dumps(entry["func"](**arguments), indent=2), False
    except Exception as exc:  # a failing tool must not stop the server
        text, failed = f"{type(exc).__name__}: {exc}", True
    return {"content": [{"type": "text", "text": text}], "isError": failed}


def error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id,
            "error": {"code": code, "message": message}}


def handle(message):
    """Return the reply to a message, or None for notifications."""
    if not isinstance(message, dict):
        return error(None, -32600, "Invalid request")
    if "id" not in message:
        return None
    request_id, method = message["id"], message.get("method")
    params = message.get("params")
    params = params if isinstance(params, dict) else {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {
            "protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "har-inspect-mcp", "version": "0.1.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [entry["info"] for entry in TOOLS.values()]}
    elif method == "tools/call":
        if params.get("name") not in TOOLS:
            return error(request_id, -32602, f"Unknown tool: {params.get('name')}")
        result = call_tool(params)
    else:
        return error(request_id, -32601, f"Method not found: {method}")
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


FILE = "Path to a .har file saved from the browser's Network panel"
LIMIT = "Maximum requests to return"


def requests(file):
    """Return the requests in a HAR file, without query strings or headers."""
    data = json.loads(Path(file).expanduser().read_text(encoding="utf-8-sig"))
    try:
        raw = data["log"]["entries"]
    except (KeyError, TypeError):
        raise ValueError("This is not a HAR file") from None
    found = []
    for entry in raw:
        url, response = urlsplit(entry["request"]["url"]), entry["response"]
        size = response.get("bodySize") or 0
        if size < 0:
            size = response.get("content", {}).get("size") or 0
        found.append({
            "method": entry["request"]["method"],
            "host": url.hostname or "",
            "url": f"{url.scheme}://{url.hostname}{url.path}",
            "status": response.get("status", 0),
            "ms": round(entry.get("time") or 0),
            "bytes": max(0, size),
            "type": response.get("content", {}).get("mimeType", "").split(";")[0],
        })
    return found


@tool("Summarize a page load: requests, size, hosts and status codes.", file=FILE)
def har_summary(file: str):
    found = requests(file)
    return {
        "requests": len(found),
        "bytes": sum(r["bytes"] for r in found),
        "statuses": dict(Counter(str(r["status"]) for r in found)),
        "hosts": dict(Counter(r["host"] for r in found).most_common(20)),
    }


@tool("List the slowest requests.", file=FILE, limit=LIMIT)
def slow_requests(file: str, limit: int = 10):
    return sorted(requests(file), key=lambda r: -r["ms"])[:max(1, limit)]


@tool("List the largest responses.", file=FILE, limit=LIMIT)
def large_responses(file: str, limit: int = 10):
    return sorted(requests(file), key=lambda r: -r["bytes"])[:max(1, limit)]


@tool("List requests that failed: blocked, or status 400 and above.", file=FILE)
def failed_requests(file: str):
    return [r for r in requests(file) if r["status"] <= 0 or r["status"] >= 400]


@tool("Find identical requests that were sent more than once.", file=FILE)
def repeated_requests(file: str):
    counts = Counter((r["method"], r["url"]) for r in requests(file))
    return [{"method": method, "url": url, "times": times}
            for (method, url), times in counts.most_common() if times > 1]


def serve(stdin, stdout):
    for line in stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except ValueError:
            reply = error(None, -32700, "Parse error")
        else:
            reply = handle(message)
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()


def main():
    serve(sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
