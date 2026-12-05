"""Compare the gs1 output shape of two binaries (the test stub and the real gs1) through edi_mcp.gs1.

Run: python tools/check_gs1_contract.py --stub tests/gs1_stub.py --real PATH
Exit 0 = same shape, 1 = a difference (one line each: "path: stub=<x> real=<y>"), 2 = a binary is missing.

It runs the fixed inputs of tests/test_gs1.py. It compares key sets, value types, valid flags,
AI codes and values, and the count of errors. It ignores free message text, except the status
token of gs1_check text (INVALID when the word INVALID is in it, else VALID).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from edi_mcp import gs1  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402
from tests.test_gs1 import BAD, ELEMENTS, GOOD, LINK, RULE_ERROR  # noqa: E402

REF_YEAR = 2026
# Free message text: compare only presence and type.
FREE_TEXT = {"title", "text"}


def status_token(code, text):
    """Return INVALID when the gs1 check text has the word INVALID, else VALID.

    The real binary prints "<code>  INVALID  <message>" for a bad code and "<code>  GTIN-13 ..."
    for a good one, so the status is the presence of the INVALID word, not a fixed column.
    """
    words = {w.strip(":,.()").upper() for w in text.split()}
    return "INVALID" if "INVALID" in words else "VALID"


def run_all(binary):
    """Return a dict of shaped results for the fixed inputs."""
    checks = gs1.check(binary, [GOOD, BAD])["results"]
    for row in checks:
        # Keep only the status word of the free text.
        row["status"] = status_token(row["code"], row.pop("text"))
    return {
        "check": checks,
        "parse": [gs1.parse(binary, [ELEMENTS], ref_year=REF_YEAR)["results"],
                  gs1.parse(binary, [RULE_ERROR], ref_year=REF_YEAR)["results"]],
        "dl_parse": gs1.parse(binary, [LINK], digital_link=True, ref_year=REF_YEAR)["results"],
    }


def compare(a, b, path="", out=None):
    """Return a list of "path: stub=<x> real=<y>" lines for each shape difference."""
    out = [] if out is None else out
    if type(a) is not type(b):
        out.append(f"{path}: stub={type(a).__name__} real={type(b).__name__}")
    elif isinstance(a, dict):
        if set(a) != set(b):
            out.append(f"{path}: stub={sorted(a)} real={sorted(b)}")
        for key in sorted(set(a) & set(b)):
            if key in FREE_TEXT:
                compare(type(a[key]).__name__, type(b[key]).__name__, f"{path}.{key}", out)
            elif key == "errors" and isinstance(a[key], list) and isinstance(b[key], list):
                compare(len(a[key]), len(b[key]), f"{path}.errors.count", out)
            else:
                compare(a[key], b[key], f"{path}.{key}", out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"{path}.length: stub={len(a)} real={len(b)}")
        for n, (x, y) in enumerate(zip(a, b)):
            compare(x, y, f"{path}[{n}]", out)
    elif a != b:
        out.append(f"{path}: stub={a} real={b}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare the gs1 output shape of the stub and the real binary.")
    ap.add_argument("--stub", required=True, help="path to tests/gs1_stub.py (or another binary)")
    ap.add_argument("--real", required=True, help="path to the real gs1 binary")
    args = ap.parse_args(argv)
    results = {}
    for label, path in (("stub", args.stub), ("real", args.real)):
        if not path or not Path(path).is_file():
            print(f"{label} binary not found: {path}")
            return 2
        try:
            results[label] = run_all(Path(path))
        except ToolError as exc:
            print(f"{label} binary does not run: {exc}")
            return 2
    diffs = compare(results["stub"], results["real"], "results")
    for line in diffs:
        print(line)
    print(f"{len(diffs)} difference(s)" if diffs else "same shape")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
