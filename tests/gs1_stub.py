"""Stand-in for the gs1 binary: prints canned CLI output for the test inputs only.

The output shape is an assumption of this repository (see README, Limits); the CI-only
test class runs the same inputs on the real binary.
"""
import json
import sys

CHECK = {
    "2000000000015": (0, "2000000000015: valid GTIN-13"),
    "2000000000016": (1, "2000000000016  INVALID  GTIN-13 check digit is wrong: expected 5, found 6"),
}
PARSE = {
    "(01)02000000000015(17)261231": {
        "valid": True, "errors": [],
        "elements": [{"ai": "01", "title": "GTIN", "value": "02000000000015", "text": "(01) 02000000000015"},
                     {"ai": "17", "title": "USE BY OR EXPIRY", "value": "261231", "text": "(17) 261231"}]},
    "(21)SERIAL-DEMO": {
        "valid": False, "errors": ["AI 21 requires AI 01 or AI 8006"],
        "elements": [{"ai": "21", "title": "SERIAL", "value": "SERIAL-DEMO", "text": "(21) SERIAL-DEMO"}]},
    "https://id.example.com/01/02000000000015/10/LOT-DEMO": {
        "valid": True, "errors": [],
        "elements": [{"ai": "01", "title": "GTIN", "value": "02000000000015", "text": "(01) 02000000000015"},
                     {"ai": "10", "title": "BATCH/LOT", "value": "LOT-DEMO", "text": "(10) LOT-DEMO"}]},
}


def main(args):
    if args[:1] == ["check"]:
        code, text = CHECK.get(args[1], (1, f"{args[1]}: unknown test input"))
        print(text)
        return code
    data = [a for a in args if not a.startswith("-") and a not in ("dl", "parse")]
    if "--ref-year" in args:
        data.remove(args[args.index("--ref-year") + 1])
    out = []
    for n, item in enumerate(data, 1):
        row = PARSE.get(item, {"valid": False, "errors": ["unknown test input"], "elements": []})
        out.append({"line": n, "input": item, **row})
    print(json.dumps(out))
    return 0 if all(r["valid"] for r in out) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
