"""summarize_document key, ship_to, lines, and totals for each clean sample."""
import unittest

from tests.helpers import call


class SummaryTests(unittest.IsolatedAsyncioTestCase):
    async def check(self, set_id, key, ship_to, lines, totals):
        err, data = await call("summarize_document", {"sample": f"{set_id}_good.edi"})
        self.assertFalse(err, data)
        got = data["sets"][0]
        self.assertEqual(got["set"], set_id)
        self.assertEqual((got["key"], got["ship_to"], got["lines"], got["totals"], got["errors"]),
                         (key, ship_to, lines, totals, 0))

    async def test_940(self):
        await self.check("940", "DEMO-1001", "Acme Distribution", 2, {"W0101": "15"})

    async def test_945(self):
        await self.check("945", "DEMO-1001", "Acme Distribution", 2, {"W1203": "14"})

    async def test_846(self):
        await self.check("846", "INV-DEMO-1001", None, 2, {"QTY02": "160"})

    async def test_947(self):
        await self.check("947", "ADJ-DEMO-1001", None, 2, {})

    async def test_856(self):
        await self.check("856", "SHIP-DEMO-3001", "Acme Distribution", 2, {"SN102": "15"})

    async def test_944(self):
        await self.check("944", "RCV-DEMO-4001", None, 2, {"W0701": "30"})


if __name__ == "__main__":
    unittest.main()
