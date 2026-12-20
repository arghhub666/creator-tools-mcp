# Contributing

Thanks for your interest in Creator Tools MCP.

## Setup

No dependencies. Python 3.9 or newer is enough.

```bash
PYTHONPATH=src python tests/test_server.py
```

## Making changes

- Keep the server dependency-free: Python standard library only.
- Every tool needs a test in `tests/test_server.py` with a real expected value.
- Tool answers must be exact and structured, never guesses.
- Update the README tool table when adding or changing a tool.

## Pull requests

Describe what changed and how you tested it. CI runs the full test
suite on Python 3.9 and 3.12.
