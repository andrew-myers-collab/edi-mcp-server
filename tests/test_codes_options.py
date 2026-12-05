"""codes_config and the x12val rule options through validate_x12 (and make_997)."""
import json
import unittest

from tests.helpers import REPO, call
from tests.helpers2 import sample_text

ADD_DZ = {"codes": {"UOM": {"add": ["DZ"]}}}


def rules(data):
    return sorted({f["rule"] for f in data["findings"]})


class CodesOptionsTests(unittest.IsolatedAsyncioTestCase):
    def assertRule(self, text, rule):
        self.assertRegex(text, rf"^Error executing tool \w+: {rule}: ")

    async def test_custom_unit_clears_cod001(self):
        text = sample_text("940_good.edi").replace("W01*10*EA*", "W01*10*DZ*")
        _, before = await call("validate_x12", {"sources": [{"text": text}]})
        self.assertEqual(rules(before), ["COD001"])
        err, after = await call("validate_x12", {"sources": [{"text": text}], "codes_config": ADD_DZ})
        self.assertFalse(err, after)
        self.assertEqual(rules(after), [])
        # make_997 passes the same code lists on to x12val.
        _, ack = await call("make_997", {"text": text})
        self.assertEqual(ack["statuses"], ["R"])
        _, ack = await call("make_997", {"text": text, "codes_config": ADD_DZ})
        self.assertEqual(ack["statuses"], ["A"])

    async def test_bad_codes_config_mcp004(self):
        bad = {"codes": {"NOPE": {"add": ["X"]}}}
        err, text = await call("validate_x12", {"sources": [{"sample": "945_good.edi"}], "codes_config": bad})
        self.assertTrue(err)
        self.assertRule(text, "MCP004")
        self.assertIn("unknown code list 'NOPE'", text)
        err, text = await call("make_997", {"sample": "945_good.edi", "codes_config": bad})
        self.assertRule(text, "MCP004")

    async def test_qty004_count_item(self):
        src = {"sources": [{"sample": "856_good.edi"}]}
        _, before = await call("validate_x12", src)
        self.assertEqual(rules(before), [])
        _, after = await call("validate_x12", {**src, "rules_config": {"options": {"QTY004": {"count": "item"}}}})
        self.assertEqual(rules(after), ["QTY004"])

    async def test_qty002_absolute_mode(self):
        # Swap ordered and shipped: 4 ordered, 5 shipped, difference 1.
        text = (sample_text("945_good.edi").replace("W12*CP*5*4*1*", "W12*CP*4*5*1*")
                .replace("W03*14*", "W03*15*"))
        _, before = await call("validate_x12", {"sources": [{"text": text}]})
        self.assertEqual(rules(before), ["QTY002"])
        cfg = {"options": {"QTY002": {"mode": "absolute"}}}
        _, after = await call("validate_x12", {"sources": [{"text": text}], "rules_config": cfg})
        self.assertEqual(rules(after), [])

    async def test_no_new_argument_gives_old_findings(self):
        manifest = json.loads((REPO / "samples" / "manifest.json").read_text(encoding="utf-8"))
        for entry in manifest["samples"]:
            with self.subTest(entry["name"]):
                src = {"sources": [{"sample": entry["name"]}]}
                _, old = await call("validate_x12", src)
                _, new = await call("validate_x12", {**src, "codes_config": None})
                self.assertEqual(old, new)
                self.assertEqual(rules(old), sorted(set(entry["expected"])))


if __name__ == "__main__":
    unittest.main()
