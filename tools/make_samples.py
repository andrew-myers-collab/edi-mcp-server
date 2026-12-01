"""Write the synthetic samples/ folder with x12val.builder. All data is fake.

Run: python tools/make_samples.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from edi_mcp.settings import load_settings, load_x12val  # noqa: E402

load_x12val(load_settings().x12val_path)
from x12val.builder import body, find, interchange, serialize  # noqa: E402

SETS = ("940", "945", "846", "947", "856", "944")


def write(folder, name, segs):
    (folder / name).write_text(serialize(segs), encoding="utf-8", newline="\n")


def main():
    folder = ROOT / "samples"
    folder.mkdir(exist_ok=True)
    entries = []

    def add(name, set_id, segs, expected):
        write(folder, name, segs)
        entries.append({"name": name, "set": set_id, "expected": expected})

    for n, set_id in enumerate(SETS, 1):
        add(f"{set_id}_good.edi", set_id, interchange(1000 + n, [(set_id, body(set_id))]), [])

    b = body("945")
    find(b, "W12")[:] = ["W12", "CC", "10", "10"]
    add("945_short_w12.edi", "945", interchange(2001, [("945", b)]), ["SEG002"])

    b = body("945")
    find(b, "W12", 1)[4] = "3"      # 5 - 4 is 1, not 3
    find(b, "W03")[1] = "15"        # lines sum to 14
    add("945_qty_mismatch.edi", "945", interchange(2002, [("945", b)]), ["QTY001", "QTY002"])

    b = body("856")
    find(b, "HL", 3)[1] = "5"       # HL01 skips 4
    find(b, "CTT")[1] = "5"         # 4 HL segments
    add("856_bad_hl.edi", "856", interchange(2003, [("856", b)]), ["HL001", "QTY004"])

    # The same 940 sent twice with the same ISA13: clean alone, DUP001 + ENV009 together.
    add("940_resend_a.edi", "940", interchange(2004, [("940", body("940"))]), [])
    add("940_resend_b.edi", "940", interchange(2004, [("940", body("940"))]), [])

    b = body("944")
    find(b, "W07")[1] = "0"
    find(b, "W14")[1] = "6"         # keep QTY001 clean
    add("944_zero_qty.edi", "944", interchange(2005, [("944", b)]), ["QTY005"])

    b = body("846")
    find(b, "CTT")[1] = "3"         # 2 LIN loops
    add("846_bad_count.edi", "846", interchange(2006, [("846", b)]), ["QTY003"])

    # The clean 945 with one W12 quantity changed (and its difference and total kept consistent).
    b = body("945")
    w12 = find(b, "W12", 1)
    w12[3], w12[4] = "3", "2"
    find(b, "W03")[1] = "13"
    add("945_v2.edi", "945", interchange(2007, [("945", b)]), [])

    manifest = {
        "note": "Synthetic data only. 'expected' lists the rule IDs when the file is validated alone.",
        "samples": entries,
        "groups": [{"files": ["940_resend_a.edi", "940_resend_b.edi"],
                    "expected": {"940_resend_a.edi": [], "940_resend_b.edi": ["DUP001", "ENV009"]}}],
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(entries)} samples to {folder}")


if __name__ == "__main__":
    main()
