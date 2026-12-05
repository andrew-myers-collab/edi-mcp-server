"""tools/check_gs1_contract.py on stub copies (the real-binary run is CI only)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import REPO, STUB

SCRIPT = REPO / "tools" / "check_gs1_contract.py"


def run(stub, real):
    return subprocess.run([sys.executable, str(SCRIPT), "--stub", str(stub), "--real", str(real)],
                          cwd=REPO, capture_output=True, text=True, timeout=120)


class Gs1ContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def changed_stub(self, old, new):
        text = STUB.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path = self.tmp / "gs1_changed.py"
        path.write_text(text.replace(old, new), encoding="utf-8")
        return path

    def test_same_shape_exit_0(self):
        copy = self.tmp / "gs1_copy.py"
        shutil.copy(STUB, copy)
        proc = run(STUB, copy)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("same shape", proc.stdout)

    def test_renamed_key_exit_1(self):
        proc = run(STUB, self.changed_stub('"ai":', '"code":'))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("results.parse[0][0].elements[0].ai: stub=01 real=", proc.stdout)

    def test_missing_binary_exit_2(self):
        proc = run(STUB, self.tmp / "no-such-gs1")
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("real binary not found", proc.stdout)

    def test_message_text_ignored(self):
        path = self.changed_stub("AI 21 requires AI 01 or AI 8006", "other words here")
        text = path.read_text(encoding="utf-8").replace("valid GTIN-13", "valid other words")
        path.write_text(text.replace('"USE BY OR EXPIRY"', '"EXPIRY DATE"'), encoding="utf-8")
        proc = run(STUB, path)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_real_check_form_same_shape(self):
        # The real gs1 prints "<code>  GTIN-13 ..." for a good code (CI log); status stays VALID.
        path = self.changed_stub('"2000000000015: valid GTIN-13"', '"2000000000015  GTIN-13  check digit 5"')
        proc = run(STUB, path)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
