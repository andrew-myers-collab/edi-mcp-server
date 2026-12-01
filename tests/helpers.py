"""Shared test helpers: settings and an in-process MCP client call."""
import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from mcp import Client

from edi_mcp.server import build_server
from edi_mcp.settings import load_settings

REPO = Path(__file__).resolve().parent.parent
STUB = REPO / "tests" / "gs1_stub.py"
NOW = datetime(2026, 12, 1, 12, 0)


def settings(**changes):
    """Return settings from the environment with a fixed 997 time and the gs1 stub."""
    return replace(load_settings(), **{"now": NOW, "gs1_bin": STUB, **changes})


async def call(name, args=None, **changes):
    """Call one tool in-process. Return (is_error, dict result or error text)."""
    async with Client(build_server(settings(**changes))) as c:
        result = await c.call_tool(name, args or {})
    text = result.content[0].text
    return result.is_error, text if result.is_error else json.loads(text)
