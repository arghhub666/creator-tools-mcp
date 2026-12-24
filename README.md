# Creator Tools MCP

[![CI](https://github.com/arghhub666/creator-tools-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/arghhub666/creator-tools-mcp/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/creator-tools-mcp)](https://pypi.org/project/creator-tools-mcp/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/arghhub666/creator-tools-mcp)
[![Creator Tools MCP on mcprush](https://mcprush.com/badge/creator-tools-mcp/score.svg)](https://mcprush.com/to/creator-tools-mcp?ref=badge)
[![M8ven Score](https://m8ven.ai/badge/mcp/arghhub666-creator-tools-mcp-xn4wj9?v=5c27f233b70427dbc460a055844be636)](https://m8ven.ai/mcp/arghhub666-creator-tools-mcp-xn4wj9?s=readme)

mcp-name: io.github.arghhub666/creator-tools

A small [Model Context Protocol](https://modelcontextprotocol.io) server with practical utilities for content creators and the AI agents that help them. Pure Python standard library, no dependencies, runs over stdio.

Ask your agent things like "is this caption color readable on white?", "when does `30 7 * * MON-FRI` run?", or "does this narration script fit 40 seconds?" and get checked numbers back instead of guesses.

## Install

With [uv](https://docs.astral.sh/uv/) (no install step needed):

```bash
uvx creator-tools-mcp
```

With pip:

```bash
pip install creator-tools-mcp
creator-tools-mcp
```

Requires Python 3.9 or newer.

## Use with an MCP client

Add the server to your client's MCP configuration:

```json
{
  "mcpServers": {
    "creator-tools": {
      "command": "uvx",
      "args": ["creator-tools-mcp"]
    }
  }
}
```

If you installed with pip, use `"command": "creator-tools-mcp"` with no arguments instead.

## Tools

| Tool | What it does | Example input |
| --- | --- | --- |
| `contrast_ratio` | WCAG contrast ratio between two colors, with AA/AAA pass or fail for normal and large text | `{"foreground": "#767676", "background": "#ffffff"}` |
| `cron_explain` | Plain-words explanation of a 5-field cron expression plus the next 5 run times in UTC | `{"expression": "30 7 * * MON-FRI"}` |
| `json_validate` | Checks JSON text and reports the exact error line and column | `{"text": "{\"a\": 1,}"}` |
| `narration_timing` | Reading time for a narration script and whether it fits 15/30/40/60 second slots | `{"script": "Welcome back to the channel...", "words_per_second": 2.3}` |
| `safe_zone_check` | Whether an element rectangle stays clear of the interface areas on a 1080x1920 vertical video | `{"x": 80, "y": 900, "width": 700, "height": 120}` |
| `video_bitrate` | Bitrate needed to hit a target file size, or the file size a bitrate produces | `{"duration_seconds": 60, "target_size_mb": 25}` |
| `aspect_ratio` | Reduced aspect ratio and the matching common format (9:16, 16:9, 4:5, ...) | `{"width": 1080, "height": 1920}` |

Safe-zone margins are approximate planning values for short-form platforms (Reels, TikTok, Shorts), which move their interfaces from time to time. Keep important text comfortably inside the reported safe area.

## Development

```bash
python -m creator_tools_mcp   # run the server on stdio
python tests/test_server.py   # protocol and tool checks
```

More creator tools and full AI-agent skills live at https://github.com/arghhub666 and on Agensi.

## License

MIT. Copyright (c) 2026 ARGH.
