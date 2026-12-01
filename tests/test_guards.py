"""Guards MCP001-MCP008 and path traversal."""
import unittest

from tests.helpers import REPO, call


class GuardTests(unittest.IsolatedAsyncioTestCase):
    async def refused(self, rule, tool, args, **changes):
        err, text = await call(tool, args, **changes)
        self.assertTrue(err, text)
        self.assertRegex(text, rf"^Error executing tool {tool}: {rule}: ")
        return text

    async def test_mcp001_too_large(self):
        await self.refused("MCP001", "parse_x12", {"sample": "945_good.edi"}, max_bytes=100)

    async def test_mcp002_unknown_sample(self):
        await self.refused("MCP002", "read_sample", {"sample": "nope.edi"})

    async def test_mcp003_both_inputs(self):
        await self.refused("MCP003", "parse_x12", {"sample": "945_good.edi", "text": "ISA"})

    async def test_mcp004_bad_config(self):
        text = await self.refused("MCP004", "validate_x12", {"sources": [{"sample": "945_good.edi"}],
                                                            "rules_config": {"rules": {"BAD001": {}}}})
        self.assertIn("unknown rule ID 'BAD001'", text)

    async def test_mcp005_position(self):
        await self.refused("MCP005", "explain_segment", {"sample": "945_good.edi", "position": 0})

    async def test_mcp006_no_gs(self):
        await self.refused("MCP006", "make_997", {"text": "ISA*00~ST*945*0001~SE*2*0001~"})

    async def test_mcp007_gs1_missing(self):
        text = await self.refused("MCP007", "gs1_check", {"codes": ["2000000000015"]},
                                  gs1_bin=REPO / "no-such-gs1")
        self.assertIn("gs1-toolkit-rs", text)

    async def test_mcp008_gs1_input(self):
        await self.refused("MCP008", "gs1_check", {"codes": ["--help"]})
        await self.refused("MCP008", "gs1_parse", {"data": []})
        await self.refused("MCP008", "gs1_parse", {"data": ["x" * 201]})
        await self.refused("MCP008", "gs1_parse", {"data": ["(01)02000000000015"], "ref_year": 1999})

    async def test_traversal_readme(self):
        await self.refused("MCP002", "read_sample", {"sample": "../README.md"})

    async def test_traversal_subfolder(self):
        await self.refused("MCP002", "parse_x12", {"sample": "samples/../x"})


if __name__ == "__main__":
    unittest.main()
