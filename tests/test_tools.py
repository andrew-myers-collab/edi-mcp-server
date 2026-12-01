"""Two tests per tool (one good, one error); one each for list_samples and read_sample."""
import unittest

from tests.helpers import call


class ToolTests(unittest.IsolatedAsyncioTestCase):
    def assertRule(self, text, rule):
        # The SDK puts "Error executing tool <name>: " before the server message.
        self.assertRegex(text, rf"^Error executing tool \w+: {rule}: ")

    async def test_list_samples(self):
        err, data = await call("list_samples")
        self.assertFalse(err)
        rows = {r["name"]: r for r in data["samples"]}
        self.assertEqual(len(rows), 14)
        self.assertEqual(rows["945_good.edi"]["expected"], "clean")
        self.assertEqual(rows["945_qty_mismatch.edi"]["expected"], "errors")
        self.assertGreater(rows["945_good.edi"]["bytes"], 106)

    async def test_read_sample(self):
        err, data = await call("read_sample", {"sample": "940_good.edi"})
        self.assertFalse(err)
        self.assertTrue(data["text"].startswith("ISA*"))

    async def test_parse_x12_good(self):
        err, data = await call("parse_x12", {"sample": "945_good.edi", "max_segments": 5})
        self.assertFalse(err)
        self.assertEqual(data["delimiters"], {"element": "*", "component": ">", "terminator": "~"})
        self.assertIsNone(data["isa_problem"])
        self.assertEqual(len(data["segments"]), 5)
        self.assertTrue(data["truncated"])
        self.assertEqual(data["envelope"]["groups"][0]["sets"], [{"set": "945", "control": "0001"}])
        err, full = await call("parse_x12", {"sample": "945_good.edi"})
        self.assertEqual(len(full["segments"]), 16)
        self.assertFalse(full["truncated"])

    async def test_parse_x12_error(self):
        err, text = await call("parse_x12", {"sample": "945_good.edi", "max_segments": 0})
        self.assertTrue(err)
        self.assertRule(text, "MCP005")

    async def test_validate_good(self):
        err, data = await call("validate_x12", {"sources": [{"sample": "945_qty_mismatch.edi"}]})
        self.assertFalse(err)
        self.assertEqual(data["summary"], {"files": 1, "errors": 2, "warnings": 0})
        first = data["findings"][0]
        self.assertEqual((first["rule"], first["segment"], first["segment_id"]), ("QTY002", 12, "W12"))
        self.assertEqual(first["file"], "945_qty_mismatch.edi")

    async def test_validate_error(self):
        err, text = await call("validate_x12", {"sources": []})
        self.assertTrue(err)
        self.assertRule(text, "MCP005")

    async def test_validate_unnamed_text_and_config(self):
        _, good = await call("read_sample", {"sample": "944_zero_qty.edi"})
        cfg = {"rules": {"QTY005": {"severity": "error"}}}
        err, data = await call("validate_x12", {"sources": [{"text": good["text"]}], "rules_config": cfg})
        self.assertFalse(err)
        self.assertEqual(data["findings"][0]["file"], "text-1")
        self.assertEqual(data["findings"][0]["severity"], "error")

    async def test_explain_rule_good(self):
        err, data = await call("explain_rule", {"rule": "qty002"})
        self.assertFalse(err)
        self.assertEqual((data["rule"], data["severity"]), ("QTY002", "error"))
        self.assertTrue(data["text"].startswith("QTY002"))

    async def test_explain_rule_error(self):
        err, text = await call("explain_rule", {"rule": "XYZ999"})
        self.assertTrue(err)
        self.assertRule(text, "MCP005")

    async def test_explain_segment_good(self):
        err, data = await call("explain_segment", {"sample": "945_qty_mismatch.edi", "position": 12})
        self.assertFalse(err)
        self.assertEqual((data["id"], data["name"]), ("W12", "Warehouse Item Detail"))
        self.assertEqual(data["elements"][1], {"ref": "W1202", "name": "Quantity Ordered", "value": "5"})
        self.assertEqual([f["rule"] for f in data["findings"]], ["QTY002"])

    async def test_explain_segment_error(self):
        err, text = await call("explain_segment", {"sample": "945_good.edi", "position": 99})
        self.assertTrue(err)
        self.assertRule(text, "MCP005")

    async def test_summarize_good(self):
        _, src = await call("read_sample", {"sample": "945_qty_mismatch.edi"})
        err, data = await call("summarize_document", {"text": src["text"]})
        self.assertFalse(err)
        self.assertEqual(data["sets"][0]["errors"], 2)
        self.assertEqual(data["sets"][0]["control"], "0001")

    async def test_summarize_error(self):
        err, text = await call("summarize_document", {})
        self.assertTrue(err)
        self.assertRule(text, "MCP003")

    async def test_make_997_good(self):
        err, data = await call("make_997", {"sample": "945_good.edi", "control": 7})
        self.assertFalse(err)
        self.assertEqual(data["statuses"], ["A"])
        self.assertIn("AK9*A*1*1*1~", data["ack"])
        self.assertIn("*261201*1200*U*00401*000000007*", data["ack"])

    async def test_make_997_error(self):
        err, text = await call("make_997", {"text": "HELLO*WORLD~"})
        self.assertTrue(err)
        self.assertRule(text, "MCP006")

    async def test_diff_good(self):
        args = {"a": {"sample": "945_good.edi"}, "b": {"sample": "945_v2.edi"}}
        err, data = await call("diff_x12", {**args, "ignore_control": True})
        self.assertFalse(err)
        self.assertFalse(data["same"])
        self.assertEqual(len(data["differences"]), 3)
        _, raw = await call("diff_x12", args)
        self.assertGreater(len(raw["differences"]), 3)
        _, same = await call("diff_x12", {"a": {"sample": "945_good.edi"}, "b": {"sample": "945_good.edi"}})
        self.assertTrue(same["same"])

    async def test_diff_error(self):
        err, text = await call("diff_x12", {"a": {"sample": "945_good.edi", "text": "x"},
                                            "b": {"sample": "945_v2.edi"}})
        self.assertTrue(err)
        self.assertRule(text, "MCP003")


if __name__ == "__main__":
    unittest.main()
