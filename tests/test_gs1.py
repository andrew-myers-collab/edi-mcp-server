"""GS1 tools on the stub binary, and the same inputs on the real gs1 binary (CI only)."""
import unittest

from edi_mcp.settings import load_settings
from tests.helpers import call

GOOD = "2000000000015"
BAD = "2000000000016"
ELEMENTS = "(01)02000000000015(17)261231"
RULE_ERROR = "(21)SERIAL-DEMO"
LINK = "https://id.example.com/01/02000000000015/10/LOT-DEMO"


class Gs1StubTests(unittest.IsolatedAsyncioTestCase):
    changes = {}

    async def test_valid_gtin(self):
        err, data = await call("gs1_check", {"codes": [GOOD]}, **self.changes)
        self.assertFalse(err, data)
        self.assertEqual((data["results"][0]["code"], data["results"][0]["valid"]), (GOOD, True))

    async def test_bad_check_digit(self):
        err, data = await call("gs1_check", {"codes": [BAD]}, **self.changes)
        self.assertFalse(err, data)
        self.assertFalse(data["results"][0]["valid"])
        self.assertIn("check digit", data["results"][0]["text"].lower())

    async def test_parse_valid(self):
        err, data = await call("gs1_parse", {"data": [ELEMENTS], "ref_year": 2026}, **self.changes)
        self.assertFalse(err, data)
        row = data["results"][0]
        self.assertTrue(row["valid"])
        self.assertEqual([e["ai"] for e in row["elements"]], ["01", "17"])

    async def test_parse_rule_error(self):
        err, data = await call("gs1_parse", {"data": [RULE_ERROR], "ref_year": 2026}, **self.changes)
        self.assertFalse(err, data)
        self.assertFalse(data["results"][0]["valid"])
        self.assertTrue(data["results"][0]["errors"])

    async def test_digital_link(self):
        err, data = await call("gs1_parse", {"data": [LINK], "digital_link": True, "ref_year": 2026},
                               **self.changes)
        self.assertFalse(err, data)
        row = data["results"][0]
        self.assertTrue(row["valid"])
        self.assertIn("01", [e["ai"] for e in row["elements"]])


REAL = load_settings().gs1_bin


@unittest.skipUnless(REAL and REAL.is_file() and REAL.suffix != ".py", "real gs1 binary not built (CI only)")
class Gs1RealTests(unittest.IsolatedAsyncioTestCase):
    async def test_same_inputs_on_real_binary(self):
        stub = Gs1StubTests()
        stub.changes = {"gs1_bin": REAL}
        for name in ("test_valid_gtin", "test_bad_check_digit", "test_parse_valid",
                     "test_parse_rule_error", "test_digital_link"):
            with self.subTest(name):
                await getattr(stub, name)()


if __name__ == "__main__":
    unittest.main()
