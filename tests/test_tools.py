"""Unit tests for the build tooling (tools/).

Run: python3 -m unittest discover -s tests -p 'test_*.py'
The language corpus tests stay in run_tests.sh; these cover the
mechanical aids that assemble the compiler variants.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import make_variants
import resolve_labels


class TestRequire(unittest.TestCase):
    def test_passes_when_true(self):
        make_variants.require(True, "unused")

    def test_fails_closed_when_false(self):
        # Regression: this was a bare assert, stripped by python -O.
        with self.assertRaises(SystemExit):
            make_variants.require(False, "expected 2 sites, rewrote 1")


class TestReplaceAllBlocks(unittest.TestCase):
    def test_counts_and_replaces_every_site(self):
        lines = ["b0 50", "e8 @rel32:emit1", "90",
                 "b0 50", "e8 @rel32:emit1"]
        out, n = make_variants.replace_all_blocks(
            lines, ["b0 50", "e8 @rel32:emit1"], ["e8 @rel32:emit_arm_push"])
        self.assertEqual(n, 2)
        self.assertEqual(out, ["e8 @rel32:emit_arm_push", "90",
                               "e8 @rel32:emit_arm_push"])


class TestResolveLabelsParse(unittest.TestCase):
    def _parse(self, text):
        import tempfile
        with tempfile.NamedTemporaryFile(
                "w", suffix=".txt", delete=False) as f:
            f.write(text)
            path = Path(f.name)
        try:
            return resolve_labels.parse(path)
        finally:
            path.unlink()

    def test_duplicate_label_is_refused(self):
        with self.assertRaises(SystemExit):
            self._parse("---- header ----\nfoo:\n 90\nfoo:\n 90\n")

    def test_bad_token_is_refused(self):
        with self.assertRaises(SystemExit):
            self._parse("---- header ----\n zz\n")


if __name__ == "__main__":
    unittest.main()
