"""Scripted session against the server in-process. Exit 0 when every result matches, else 1.

Run: python demo.py            (add --extended for the Round 1 feature lines)
"""
import asyncio
import json
import sys

from mcp import Client

from edi_mcp.server import build_server
from edi_mcp.settings import X12valMissing, load_settings

failures = []


def expect(ok, label):
    if not ok:
        failures.append(label)


async def session(c):
    async def call(name, args=None):
        result = await c.call_tool(name, args or {})
        text = result.content[0].text
        return result.is_error, text if result.is_error else json.loads(text)

    _, data = await call("list_samples")
    print(f"> list_samples -> {len(data['samples'])} samples")
    expect(len(data["samples"]) == 14, "list_samples")

    _, data = await call("validate_x12", {"sources": [{"sample": "945_qty_mismatch.edi"}]})
    f = data["findings"][0]
    print(f"> validate_x12 945_qty_mismatch.edi -> {data['summary']['errors']} error(s)")
    print(f"   seg {f['segment']} {f['segment_id']} {f['rule']}: {f['message']}")
    expect(data["summary"]["errors"] == 2 and f["rule"] == "QTY002", "validate_x12")

    _, data = await call("explain_rule", {"rule": "QTY002"})
    print("> explain_rule QTY002 -> " + " | ".join([ln for ln in data["text"].splitlines() if ln.strip()][:3]))
    expect(data["severity"] == "error", "explain_rule")

    _, data = await call("explain_segment", {"sample": "945_qty_mismatch.edi", "position": 12})
    el = data["elements"][1]
    print(f"> explain_segment 945_qty_mismatch.edi pos 12 -> {data['id']} {data['name']}: "
          f"{el['ref']} {el['name']} = {el['value']} ...")
    expect(data["id"] == "W12" and el["value"] == "5", "explain_segment")

    _, data = await call("summarize_document", {"sample": "945_good.edi"})
    s = data["sets"][0]
    print(f"> summarize_document 945_good.edi -> {s['set']} key {s['key']}, ship to {s['ship_to']}, "
          f"{s['lines']} lines, shipped {s['totals'].get('W1203')}")
    expect((s["key"], s["ship_to"], s["lines"], s["totals"].get("W1203")) ==
           ("DEMO-1001", "Acme Distribution", 2, "14"), "summarize_document")

    _, data = await call("diff_x12", {"a": {"sample": "945_good.edi"}, "b": {"sample": "945_v2.edi"},
                                      "ignore_control": True})
    print(f"> diff_x12 945_good.edi 945_v2.edi (ignore control) -> {len(data['differences'])} difference(s)")
    expect(len(data["differences"]) == 3, "diff_x12")

    _, data = await call("make_997", {"sample": "945_qty_mismatch.edi"})
    print(f"> make_997 945_qty_mismatch.edi -> AK9*{data['statuses'][0]}")
    expect(data["statuses"] == ["R"], "make_997")

    err, data = await call("gs1_check", {"codes": ["2000000000016"]})
    if err and "MCP007" in data:
        print("> gs1_check 2000000000016 -> SKIPPED (gs1 binary not found; build gs1-toolkit-rs or set GS1_BIN)")
    else:
        row = data["results"][0] if not err else {"valid": None, "text": data}
        print(f"> gs1_check 2000000000016 -> {'valid' if row['valid'] else 'invalid'}, {row['text']}")
        expect(row["valid"] is False, "gs1_check")

    err, data = await call("read_sample", {"sample": "../README.md"})
    refused = err and ": MCP002: " in data
    print(f"> guard: sample \"../README.md\" -> {'refused MCP002' if refused else 'NOT refused'}")
    expect(refused, "guard")


async def extended(c):
    """Round 1 features: dictionary resource, codes_config, and x12val rule options."""
    async def call(name, args):
        result = await c.call_tool(name, args)
        return json.loads(result.content[0].text)

    res = await c.read_resource("x12://dictionary")
    count = len(json.loads(res.contents[0].text)["segments"])
    print(f"> resource x12://dictionary -> {count} segments")
    expect(count >= 39, "dictionary")

    text = (await call("read_sample", {"sample": "940_good.edi"}))["text"].replace("W01*10*EA*", "W01*10*DZ*")
    before = await call("validate_x12", {"sources": [{"text": text}]})
    after = await call("validate_x12", {"sources": [{"text": text}],
                                        "codes_config": {"codes": {"UOM": {"add": ["DZ"]}}}})
    print(f"> validate_x12 940 with unit DZ -> {before['summary']['errors']} error(s); "
          f"with codes_config UOM add DZ -> {after['summary']['errors']} error(s)")
    expect((before["summary"]["errors"], after["summary"]["errors"]) == (1, 0), "codes_config")

    data = await call("validate_x12", {"sources": [{"sample": "856_good.edi"}],
                                       "rules_config": {"options": {"QTY004": {"count": "item"}}}})
    rules = sorted({f["rule"] for f in data["findings"]})
    print(f"> validate_x12 856_good.edi with QTY004 count=item -> {', '.join(rules) or 'clean'}")
    expect(rules == ["QTY004"], "rules options")


async def main():
    try:
        server = build_server(load_settings())
    except X12valMissing as exc:
        print(exc)
        return 1
    async with Client(server) as c:
        await session(c)
        if "--extended" in sys.argv[1:]:
            await extended(c)
    if failures:
        print("FAILED: " + ", ".join(failures))
        return 1
    print("all expected results matched")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
