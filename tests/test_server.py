"""Spawn the server and exercise the MCP protocol end to end.

Run from the project root:  python tests/test_server.py
"""

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")


def main():
    env = dict(os.environ, PYTHONPATH=SRC)
    proc = subprocess.Popen(
        [sys.executable, "-m", "creator_tools_mcp"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        text=True, env=env, cwd=ROOT,
    )
    counter = [0]

    def send(message):
        proc.stdin.write(json.dumps(message) + "\n")
        proc.stdin.flush()

    def request(method, params=None):
        counter[0] += 1
        request_id = counter[0]
        send({"jsonrpc": "2.0", "id": request_id, "method": method,
              "params": params or {}})
        line = proc.stdout.readline()
        assert line, f"no response for {method}"
        response = json.loads(line)
        assert response["id"] == request_id, response
        return response

    def call_tool(name, arguments):
        response = request("tools/call", {"name": name, "arguments": arguments})
        result = response["result"]
        text = result["content"][0]["text"]
        return result.get("isError", False), text

    try:
        # initialize negotiates the client's protocol version
        response = request("initialize", {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "0"},
        })
        result = response["result"]
        assert result["protocolVersion"] == "2025-03-26", result
        assert result["serverInfo"] == {"name": "creator-tools", "version": "1.0.1"}
        assert "tools" in result["capabilities"]
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        print("ok initialize")

        response = request("ping")
        assert response["result"] == {}
        print("ok ping")

        response = request("tools/list")
        names = [tool["name"] for tool in response["result"]["tools"]]
        expected = ["contrast_ratio", "cron_explain", "json_validate",
                    "narration_timing", "safe_zone_check", "video_bitrate",
                    "aspect_ratio"]
        assert names == expected, names
        for tool in response["result"]["tools"]:
            assert tool["description"] and tool["inputSchema"]["type"] == "object"
        print("ok tools/list:", ", ".join(names))

        is_error, text = call_tool("contrast_ratio",
                                   {"foreground": "#000000", "background": "#ffffff"})
        data = json.loads(text)
        assert not is_error and data["ratio"] == 21.0 and data["aaa_normal_text"], data
        print("ok contrast_ratio", data["summary"])

        is_error, text = call_tool("cron_explain", {"expression": "30 7 * * MON-FRI"})
        data = json.loads(text)
        assert not is_error and len(data["next_runs_utc"]) == 5, data
        assert all(run.endswith("T07:30:00Z") for run in data["next_runs_utc"]), data
        print("ok cron_explain", data["explanation"], data["next_runs_utc"][0])

        is_error, text = call_tool("json_validate", {"text": '{"a": 1,}'})
        data = json.loads(text)
        assert not is_error and data["valid"] is False and data["line"] == 1, data
        is_error, text = call_tool("json_validate", {"text": '{"a": [1, 2]}'})
        data = json.loads(text)
        assert not is_error and data["valid"] is True and data["keys"] == ["a"], data
        print("ok json_validate")

        script = " ".join(["word"] * 92)
        is_error, text = call_tool("narration_timing", {"script": script})
        data = json.loads(text)
        assert not is_error and data["word_count"] == 92, data
        assert data["estimated_seconds"] == 40.0 and 40 in data["fits_within_seconds"], data
        print("ok narration_timing", data["summary"])

        is_error, text = call_tool("safe_zone_check",
                                   {"x": 80, "y": 900, "width": 700, "height": 120})
        data = json.loads(text)
        assert not is_error and data["inside_safe_area"] is True, data
        is_error, text = call_tool("safe_zone_check",
                                   {"x": 900, "y": 1700, "width": 150, "height": 100})
        data = json.loads(text)
        assert not is_error and data["inside_safe_area"] is False and data["warnings"], data
        print("ok safe_zone_check", data["summary"])

        is_error, text = call_tool("video_bitrate",
                                   {"duration_seconds": 60, "target_size_mb": 25})
        data = json.loads(text)
        assert not is_error and abs(data["required_total_bitrate_kbps"] - 3333.3) < 0.2, data
        is_error, text = call_tool("video_bitrate",
                                   {"duration_seconds": 60, "bitrate_kbps": 8000})
        data = json.loads(text)
        assert not is_error and data["estimated_file_size_mb"] == 60.0, data
        print("ok video_bitrate", data["summary"])

        is_error, text = call_tool("aspect_ratio", {"width": 1080, "height": 1920})
        data = json.loads(text)
        assert not is_error and data["reduced_ratio"] == "9:16", data
        assert "9:16" in data["matching_format"], data
        print("ok aspect_ratio", data["summary"])

        # bad input is a tool error, not a crash
        is_error, text = call_tool("contrast_ratio",
                                   {"foreground": "banana", "background": "#fff"})
        assert is_error and "banana" in text, text
        is_error, text = call_tool("no_such_tool", {})
        assert is_error, text
        response = request("no/such/method")
        assert response["error"]["code"] == -32601, response
        print("ok error handling")
    finally:
        proc.stdin.close()
        proc.wait(timeout=10)
    assert proc.returncode == 0, proc.returncode
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
