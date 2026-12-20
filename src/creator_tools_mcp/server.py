"""Creator Tools MCP server: MCP over stdio, JSON-RPC 2.0, stdlib only."""

from __future__ import annotations

import json
import sys

from . import __version__
from .tools import TOOLS, TOOL_HANDLERS, ToolError

SERVER_NAME = "creator-tools"
DEFAULT_PROTOCOL_VERSION = "2025-03-26"


def _result(request_id, result):
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id,
            "error": {"code": code, "message": message}}


def handle_message(message):
    """Handle one JSON-RPC message. Returns a response dict or None."""
    if not isinstance(message, dict):
        return _error(None, -32600, "Invalid Request")
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}

    if method is None:
        return None  # a response from the client; nothing to do
    if method.startswith("notifications/"):
        return None

    if method == "initialize":
        protocol = params.get("protocolVersion") or DEFAULT_PROTOCOL_VERSION
        return _result(request_id, {
            "protocolVersion": protocol,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": __version__},
            "instructions": "Practical creator utilities: contrast, cron, JSON, "
                            "narration timing, safe zones, bitrate and aspect ratio.",
        })
    if method == "ping":
        return _result(request_id, {})
    if method == "tools/list":
        tools = [{key: tool[key] for key in ("name", "description", "inputSchema")}
                 for tool in TOOLS]
        return _result(request_id, {"tools": tools})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            return _result(request_id, {
                "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
                "isError": True,
            })
        if not isinstance(arguments, dict):
            return _result(request_id, {
                "content": [{"type": "text", "text": "arguments must be an object"}],
                "isError": True,
            })
        try:
            output = handler(**arguments)
        except ToolError as error:
            return _result(request_id, {
                "content": [{"type": "text", "text": str(error)}],
                "isError": True,
            })
        except TypeError as error:
            return _result(request_id, {
                "content": [{"type": "text",
                             "text": f"Invalid arguments for {name}: {error}"}],
                "isError": True,
            })
        return _result(request_id, {
            "content": [{"type": "text",
                         "text": json.dumps(output, ensure_ascii=False)}],
            "structuredContent": output,
            "isError": False,
        })
    return _error(request_id, -32601, f"Method not found: {method}")


def main(stdin=None, stdout=None):
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response = _error(None, -32700, "Parse error")
        else:
            response = handle_message(message)
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()


if __name__ == "__main__":
    main()
