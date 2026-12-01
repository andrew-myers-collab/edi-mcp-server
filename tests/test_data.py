"""Manifest, dictionary, resources, and prompt."""
import json
import unittest

from mcp import Client

from edi_mcp.dictionary import UNKNOWN, describe
from edi_mcp.server import build_server
from edi_mcp.settings import load_x12val
from tests.helpers import REPO, call, settings

x12val = load_x12val(settings().x12val_path)


class ManifestTests(unittest.IsolatedAsyncioTestCase):
    async def test_every_sample_matches_manifest(self):
        manifest = json.loads((REPO / "samples" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["samples"]), 14)
        for entry in manifest["samples"]:
            with self.subTest(entry["name"]):
                _, data = await call("validate_x12", {"sources": [{"sample": entry["name"]}]})
                self.assertEqual(sorted({f["rule"] for f in data["findings"]}), sorted(entry["expected"]))
        for group in manifest["groups"]:
            _, data = await call("validate_x12", {"sources": [{"sample": n} for n in group["files"]]})
            for name, expected in group["expected"].items():
                got = sorted({f["rule"] for f in data["findings"] if f["file"] == name})
                self.assertEqual(got, sorted(expected), name)


class DictionaryTests(unittest.TestCase):
    def test_w12_names(self):
        name, rows = describe("W12", ["W12", "CC", "10", "10", "0"])
        self.assertEqual(name, "Warehouse Item Detail")
        self.assertEqual([r["name"] for r in rows], ["Shipment/Order Status Code", "Quantity Ordered",
                                                     "Number of Units Shipped", "Quantity Difference"])
        self.assertEqual(rows[1]["ref"], "W1202")

    def test_unknown_segment(self):
        name, rows = describe("ZZ9", ["ZZ9", "a", "b"])
        self.assertEqual(name, UNKNOWN)
        self.assertEqual([(r["ref"], r["name"]) for r in rows], [("ZZ901", "ZZ901"), ("ZZ902", "ZZ902")])

    def test_every_spec_segment_has_a_name(self):
        ids = set(x12val.validator.SEGMENT_SPECS) | {"ISA", "GS", "ST", "SE", "GE", "IEA"}
        for seg_id in ids:
            with self.subTest(seg_id):
                name, rows = describe(seg_id, [seg_id] + ["x"] * 3)
                self.assertNotEqual(name, UNKNOWN)
                self.assertNotEqual(rows[0]["name"], UNKNOWN)


class ResourceTests(unittest.IsolatedAsyncioTestCase):
    async def test_rules_resource(self):
        async with Client(build_server(settings())) as c:
            res = await c.read_resource("x12://rules")
        rules = json.loads(res.contents[0].text)["rules"]
        self.assertEqual({r["rule"] for r in rules}, set(x12val.validator.RULES))

    async def test_sample_resource(self):
        async with Client(build_server(settings())) as c:
            res = await c.read_resource("x12://samples/945_good.edi")
        expected = (REPO / "samples" / "945_good.edi").read_text(encoding="utf-8")
        self.assertEqual(res.contents[0].text, expected)

    async def test_prompt_names_sample(self):
        async with Client(build_server(settings())) as c:
            res = await c.get_prompt("review_edi_file", {"sample": "856_bad_hl.edi"})
        text = res.messages[0].content.text
        self.assertIn("856_bad_hl.edi", text)
        self.assertIn("validate_x12", text)


if __name__ == "__main__":
    unittest.main()
