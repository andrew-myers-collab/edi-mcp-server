"""Element dictionary coverage and the x12://dictionary resource."""
import json
import unittest

from mcp import Client

from edi_mcp.dictionary import SEGMENTS
from edi_mcp.server import build_server
from edi_mcp.settings import load_x12val
from tests.helpers import call, settings
from tests.helpers2 import sample_text

EXTRA = ("N2", "N3", "N4", "G62", "REF", "DTM", "LX", "MAN", "TD1", "TD5", "PRF", "PO4", "CTT",
         "W27", "W03", "W17")


class DictionaryTests(unittest.IsolatedAsyncioTestCase):
    def test_every_set_order_id_has_a_name(self):
        x12val = load_x12val(settings().x12val_path)
        ids = {sid for order in x12val.validator.SET_ORDER.values() for sid in order} | set(EXTRA)
        self.assertEqual(sorted(ids - set(SEGMENTS)), [])

    async def test_n4_named_elements(self):
        text = sample_text("940_good.edi")
        pos = next(n for n, seg in enumerate(text.split("~"), 1) if seg.strip().startswith("N4*"))
        err, data = await call("explain_segment", {"text": text, "position": pos})
        self.assertFalse(err, data)
        self.assertEqual((data["id"], data["name"]), ("N4", "Geographic Location"))
        self.assertEqual(data["elements"][0]["name"], "City Name")
        self.assertNotIn("(not in dictionary)", [e["name"] for e in data["elements"]])

    async def test_unknown_zzz_unchanged(self):
        text = sample_text("945_good.edi").replace("LX*1~", "ZZZ*A*B~", 1)
        pos = next(n for n, seg in enumerate(text.split("~"), 1) if seg.strip().startswith("ZZZ*"))
        err, data = await call("explain_segment", {"text": text, "position": pos})
        self.assertFalse(err, data)
        self.assertEqual(data["name"], "(not in dictionary)")
        self.assertEqual([(e["ref"], e["name"]) for e in data["elements"]], [("ZZZ01", "ZZZ01"), ("ZZZ02", "ZZZ02")])

    async def test_resource_sorted_json(self):
        async with Client(build_server(settings())) as c:
            result = await c.read_resource("x12://dictionary")
        data = json.loads(result.contents[0].text)
        ids = [s["id"] for s in data["segments"]]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(ids), len(SEGMENTS))
        n4 = next(s for s in data["segments"] if s["id"] == "N4")
        self.assertEqual(n4["elements"][0], {"ref": "N401", "name": "City Name"})
        self.assertEqual(set(n4), {"id", "name", "elements"})


if __name__ == "__main__":
    unittest.main()
