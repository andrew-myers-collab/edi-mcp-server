"""Run the gs1 binary of gs1-toolkit-rs. All GS1 data rules stay in that repository."""
import json
import subprocess
import sys
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

MAX_ITEMS = 20
MAX_LEN = 200


def check_items(items, ref_year=None):
    """MCP008: refuse an empty or long list, a long item, an option-like item, or a bad year."""
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_ITEMS:
        raise ToolError(f"MCP008: give 1 to {MAX_ITEMS} items")
    for item in items:
        if not isinstance(item, str) or len(item) > MAX_LEN:
            raise ToolError(f"MCP008: each item must be a string of at most {MAX_LEN} characters")
        if item.startswith("-"):
            raise ToolError(f"MCP008: item '{item[:20]}' starts with '-'; options are not accepted")
    if ref_year is not None and not 2000 <= ref_year <= 2099:
        raise ToolError("MCP008: ref_year must be from 2000 to 2099")


def run(binary, args):
    """Run gs1 with args. Exit code 1 means invalid data, so return it. Raise MCP007 on a tool failure."""
    help_text = "build gs1-toolkit-rs (cargo build --release) or set GS1_BIN"
    if not binary or not Path(binary).is_file():
        raise ToolError(f"MCP007: gs1 binary not found at {binary}; {help_text}")
    # A .py stub (used in tests) runs under this Python interpreter.
    cmd = [sys.executable, str(binary)] if str(binary).endswith(".py") else [str(binary)]
    try:
        proc = subprocess.run(cmd + args, shell=False, timeout=10, capture_output=True,
                              text=True, encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ToolError(f"MCP007: gs1 binary at {binary} does not run ({exc}); {help_text}") from exc
    if proc.returncode not in (0, 1):
        raise ToolError(f"MCP007: gs1 exited with code {proc.returncode}: {proc.stderr.strip()[:300]}")
    return proc


def check(binary, codes):
    """Return {"results": [...]} with one `gs1 check` run per code."""
    check_items(codes)
    results = []
    for code in codes:
        proc = run(binary, ["check", code])
        text = (proc.stdout.strip() or proc.stderr.strip())
        results.append({"code": code, "valid": proc.returncode == 0, "text": text})
    return {"results": results}


def parse(binary, data, digital_link=False, ref_year=None):
    """Return {"results": [...]} from `gs1 parse --rules --json` or `gs1 dl parse --json`."""
    check_items(data, ref_year)
    args = ["dl", "parse", "--json"] if digital_link else ["parse", "--rules", "--json"]
    if ref_year is not None:
        args += ["--ref-year", str(ref_year)]
    proc = run(binary, args + data)
    try:
        raw = json.loads(proc.stdout)
    except json.JSONDecodeError:
        # Accept JSON Lines too: one object per input.
        try:
            raw = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        except json.JSONDecodeError as exc:
            raise ToolError(f"MCP007: gs1 output is not JSON: {proc.stdout.strip()[:200]}") from exc
    if isinstance(raw, dict):
        raw = raw.get("results", [raw])
    return {"results": [shape(n, item, data) for n, item in enumerate(raw, 1)]}


def shape(n, item, data):
    """Map one gs1 JSON result to the tool result keys."""
    errors = item.get("errors") or []
    elements = [{"ai": e.get("ai", ""), "title": e.get("title", ""), "value": e.get("value", ""),
                 "text": e.get("text", "")} for e in item.get("elements") or []]
    return {
        "line": item.get("line", n),
        "input": item.get("input", data[n - 1] if n <= len(data) else ""),
        "valid": bool(item.get("valid", not errors)),
        "elements": elements,
        "errors": [e if isinstance(e, str) else json.dumps(e) for e in errors],
    }
