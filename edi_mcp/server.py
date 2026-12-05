"""MCP server that gives a model exact X12 tools built on x12val."""
import json
import re
from dataclasses import asdict
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError

from . import gs1
from .dictionary import describe, table
from .settings import load_x12val

NAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
# Set ID -> the line segment that summarize_document counts.
LINE_SEGMENTS = {"940": "W01", "945": "W12", "846": "LIN", "947": "W19", "856": "SN1", "944": "W07"}
# Set ID -> (segment, element) that x12val QTY001 sums. The 947 has no QTY001 check.
TOTALS = {"940": ("W01", 1), "945": ("W12", 3), "846": ("QTY", 2), "856": ("SN1", 2), "944": ("W07", 1)}
SOURCE_KEYS = {"name", "text", "sample"}


def fail(rule, message):
    raise ToolError(f"{rule}: {message}")


class Samples:
    """The synthetic sample files listed in samples/manifest.json."""

    def __init__(self, folder):
        self.folder = Path(folder)
        manifest = json.loads((self.folder / "manifest.json").read_text(encoding="utf-8"))
        self.entries = {e["name"]: e for e in manifest["samples"]
                        if NAME_RE.match(e["name"]) and (self.folder / e["name"]).is_file()}
        self.groups = manifest.get("groups", [])

    def path(self, name):
        """MCP002: return the path for an exact sample name. Never join a model string into a path."""
        if not isinstance(name, str) or not NAME_RE.match(name) or name not in self.entries:
            fail("MCP002", f"sample '{str(name)[:64]}' is not a name from list_samples")
        return self.folder / self.entries[name]["name"]

    def text(self, name):
        return self.path(name).read_text(encoding="utf-8")


def finding_dict(f):
    return asdict(f)


def build_server(settings):
    """Return an MCPServer with 11 tools, 3 resources, and 1 prompt."""
    x12val = load_x12val(settings.x12val_path)
    parser, validator = x12val.parser, x12val.validator
    samples = Samples(settings.samples_dir)
    server = MCPServer("edi-mcp-server", log_level="WARNING", instructions=(
        "Exact X12 tools for 940, 945, 846, 947, 856, 944 files. Call validate_x12 before you explain a "
        "failure, and cite rule IDs and segment positions from the results."))

    def read_input(text=None, sample=None):
        """Return the X12 text from exactly one of text or sample (MCP003, MCP002, MCP001)."""
        if (text is None) == (sample is None):
            fail("MCP003", "give exactly one of 'text' or 'sample'")
        if sample is not None:
            text = samples.text(sample)
        if not isinstance(text, str):
            fail("MCP003", "'text' must be a string")
        size = len(text.encode("utf-8"))
        if size > settings.max_bytes:
            fail("MCP001", f"input is {size} bytes; the limit is {settings.max_bytes} (EDI_MCP_MAX_BYTES)")
        return text

    def read_source(src):
        if not isinstance(src, dict) or set(src) - SOURCE_KEYS:
            fail("MCP003", "each source is an object with 'text' or 'sample' and an optional 'name'")
        return read_input(src.get("text"), src.get("sample"))

    def read_codes(codes_config):
        """MCP004: return x12val code lists, or None for the x12val defaults."""
        if codes_config is None:
            return None
        try:
            return x12val.codes.parse_codes(codes_config, "codes_config")
        except ValueError as exc:
            fail("MCP004", str(exc))

    def in_range(rule, label, value, low, high):
        if not isinstance(value, int) or not low <= value <= high:
            fail(rule, f"{label} must be from {low} to {high}; got {value}")

    @server.tool()
    def list_samples() -> dict:
        """List the synthetic sample files. Pass a name as 'sample' to the other tools."""
        rows = []
        for name, entry in samples.entries.items():
            rows.append({"name": name, "set": entry["set"], "bytes": samples.path(name).stat().st_size,
                         "expected": "errors" if entry["expected"] else "clean"})
        return {"samples": rows}

    @server.tool()
    def read_sample(sample: str) -> dict:
        """Return the raw X12 text of one sample file."""
        return {"name": sample, "text": read_input(sample=sample)}

    @server.tool()
    def parse_x12(text: str | None = None, sample: str | None = None, max_segments: int = 500) -> dict:
        """Split X12 into numbered segments and elements, with the delimiters and envelope."""
        in_range("MCP005", "max_segments", max_segments, 1, 5000)
        text = read_input(text, sample)
        elem, comp, term, _ = parser.find_delimiters(text.lstrip("﻿ \t\r\n"))
        segments, isa_problem = parser.parse_text(text)
        return {
            "delimiters": {"element": elem, "component": comp, "terminator": term},
            "isa_problem": isa_problem,
            "envelope": envelope(segments),
            "segments": [{"pos": s.pos, "id": s.id, "elements": s.elements[1:]} for s in segments[:max_segments]],
            "truncated": len(segments) > max_segments,
        }

    @server.tool()
    def validate_x12(sources: list[dict], rules_config: dict | None = None,
                     codes_config: dict | None = None) -> dict:
        """Validate 1-20 X12 sources in one run, so duplicate checks work across files.

        Each source is {"name"?, "text"?, "sample"?} with exactly one of text or sample.
        rules_config may hold x12val "options" (QTY002 mode, QTY004 count). codes_config adds
        or replaces x12val code lists, for example {"codes": {"UOM": {"add": ["DZ"]}}}.
        """
        if not isinstance(sources, list) or not 1 <= len(sources) <= 20:
            fail("MCP005", "sources must hold 1 to 20 items")
        config = None
        if rules_config is not None:
            try:
                config = x12val.rules_config.parse_config(rules_config, "rules_config")
            except ValueError as exc:
                fail("MCP004", str(exc))
        codes = read_codes(codes_config)
        pairs, unnamed = [], 0
        for src in sources:
            text = read_source(src)
            name = src.get("name") or src.get("sample")
            if not name:
                unnamed += 1
                name = f"text-{unnamed}"
            pairs.append((str(name), text))
        findings = validator.validate(pairs, config, codes)
        return {"summary": {"files": len(pairs),
                            "errors": sum(f.severity == "error" for f in findings),
                            "warnings": sum(f.severity == "warning" for f in findings)},
                "findings": [finding_dict(f) for f in findings]}

    @server.tool()
    def explain_rule(rule: str) -> dict:
        """Explain one x12val rule ID, with a bad and a good example."""
        key = str(rule).strip().upper()
        if key not in validator.RULES:
            fail("MCP005", f"unknown rule ID '{str(rule)[:20]}'; read x12://rules for the catalog")
        try:
            text = x12val.explain.explain(key)
        except KeyError:
            text = validator.RULES[key][1]
        return {"rule": key, "severity": validator.RULES[key][0], "text": text}

    @server.tool()
    def explain_segment(position: int, text: str | None = None, sample: str | None = None) -> dict:
        """Name one segment (1-based position) and each of its elements, with its findings."""
        text = read_input(text, sample)
        segments, _ = parser.parse_text(text)
        in_range("MCP005", "position", position, 1, len(segments))
        seg = segments[position - 1]
        name, elements = describe(seg.id, seg.elements)
        findings = validator.validate([(sample or "input", text)])
        return {"pos": seg.pos, "id": seg.id, "name": name, "elements": elements,
                "findings": [finding_dict(f) for f in findings if f.segment == seg.pos]}

    @server.tool()
    def summarize_document(text: str | None = None, sample: str | None = None) -> dict:
        """Summarize each transaction set: key, ship-to, line count, totals, and error count."""
        text = read_input(text, sample)
        segments, _ = parser.parse_text(text)
        findings = validator.validate([(sample or "input", text)])
        return {"sets": [summarize(body, findings, validator) for body in transaction_sets(segments)]}

    @server.tool()
    def make_997(text: str | None = None, sample: str | None = None, control: int = 1,
                 codes_config: dict | None = None) -> dict:
        """Build a 997 functional acknowledgment for the input from the x12val findings."""
        in_range("MCP005", "control", control, 1, 999_999_999)
        codes = read_codes(codes_config)
        text = read_input(text, sample)
        try:
            ack, statuses = x12val.ack.build_997(sample or "input", text, control=control, now=settings.now,
                                                 codes=codes)
        except ValueError as exc:
            fail("MCP006", str(exc))
        return {"ack": ack, "statuses": statuses}

    @server.tool()
    def diff_x12(a: dict, b: dict, ignore_control: bool = False) -> dict:
        """Compare two X12 inputs segment by segment. a and b are {"text"} or {"sample"} objects."""
        lines = x12val.diff.diff_texts(read_source(a), read_source(b), ignore_control=ignore_control)
        return {"same": not lines, "differences": lines}

    @server.tool()
    def gs1_check(codes: list[str]) -> dict:
        """Check GTIN-8/12/13/14 or SSCC-18 length and check digit with the gs1 binary."""
        return gs1.check(settings.gs1_bin, codes)

    @server.tool()
    def gs1_parse(data: list[str], digital_link: bool = False, ref_year: int | None = None) -> dict:
        """Parse GS1 element strings (or GS1 Digital Links) and apply the GS1 rules with the gs1 binary."""
        return gs1.parse(settings.gs1_bin, data, digital_link, ref_year)

    @server.resource("x12://rules", mime_type="application/json")
    def rules_resource() -> str:
        """The x12val rule catalog."""
        return json.dumps({"rules": [{"rule": r, "severity": s, "text": t}
                                     for r, (s, t) in validator.RULES.items()]}, indent=1)

    @server.resource("x12://dictionary", mime_type="application/json")
    def dictionary_resource() -> str:
        """The segment and element names, sorted by segment ID."""
        return json.dumps({"segments": table()}, indent=1)

    @server.resource("x12://samples/{name}", mime_type="text/plain")
    def sample_resource(name: str) -> str:
        """The raw text of one sample file."""
        try:
            return samples.text(name)
        except ToolError as exc:
            raise ResourceError(str(exc)) from exc

    @server.prompt()
    def review_edi_file(sample: str) -> str:
        """Steps to review one sample file."""
        samples.path(sample)
        return (f"Review the X12 sample '{sample}'.\n"
                f"1. Call validate_x12 with sources=[{{\"sample\": \"{sample}\"}}].\n"
                "2. Call explain_rule for each rule ID in the findings.\n"
                f"3. Call summarize_document with sample=\"{sample}\".\n"
                "4. For each finding, call explain_segment at its position and propose a fix. "
                "Cite the rule ID and segment position. Do not claim a check of a trading "
                "partner's implementation guide.")

    return server


def envelope(segments):
    """Return the ISA and GS/ST control numbers in the input."""
    isa = next((s for s in segments if s.id == "ISA"), None)
    groups = []
    for s in segments:
        if s.id == "GS":
            groups.append({"functional_id": s.get(1).strip(), "control": s.get(6).strip(), "sets": []})
        elif s.id == "ST" and groups:
            groups[-1]["sets"].append({"set": s.get(1).strip(), "control": s.get(2).strip()})
    return {"isa_control": isa.get(13).strip() if isa else None,
            "sender": isa.get(6).strip() if isa else None,
            "receiver": isa.get(8).strip() if isa else None,
            "groups": groups}


def transaction_sets(segments):
    """Return a list of segment lists, ST to SE (or to the next envelope segment)."""
    sets, body = [], None
    for s in segments:
        if s.id == "ST":
            body = [s]
            sets.append(body)
        elif body is not None:
            if s.id in ("GS", "GE", "ISA", "IEA"):
                body = None
                continue
            body.append(s)
            if s.id == "SE":
                body = None
    return sets


def summarize(body, findings, validator):
    st = body[0]
    set_id = st.get(1).strip()
    key = None
    if set_id in validator.SET_SPECS:
        key_id, key_pos = validator.SET_SPECS[set_id]["key"]
        key_seg = next((s for s in body if s.id == key_id), None)
        key = key_seg.get(key_pos).strip() if key_seg else None
    ship_to = next((s.get(2).strip() for s in body if s.id == "N1" and s.get(1).strip() == "ST"), None)
    totals = {}
    if set_id in TOTALS:
        seg_id, pos = TOTALS[set_id]
        value = validator.total([s for s in body if s.id == seg_id], pos)
        if value is not None:
            totals[f"{seg_id}{pos:02d}"] = str(value)
    first, last = body[0].pos, body[-1].pos
    return {"set": set_id, "control": st.get(2).strip(), "key": key, "ship_to": ship_to,
            "lines": sum(s.id == LINE_SEGMENTS.get(set_id) for s in body), "totals": totals,
            "errors": sum(f.severity == "error" and first <= f.segment <= last for f in findings)}
