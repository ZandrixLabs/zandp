"""Tests for the stage-1 lexer (src/stage1/lexer.zp).

The lexer is written in ZandP, so these compile it with the
stage-0 compiler in dist/ and run it. Golden cases pin the
token stream for indentation, newlines, and augmented
assignment; the corpus check runs it over every .zp file in
the repo and checks the stream stays well formed.

Run: python3 -m unittest discover -s tests -p 'test_*.py'
"""

import platform
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPILER = ROOT / "dist" / "zandp-linux-x86_64"
LEXER_SRC = ROOT / "src" / "stage1" / "lexer.zp"


@unittest.skipUnless(
    platform.system() == "Linux" and platform.machine() == "x86_64"
    and COMPILER.exists(),
    "needs the Linux x86-64 stage-0 compiler in dist/",
)
class TestStage1Lexer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.lexer = Path(cls.tmp.name) / "lexer"
        with open(LEXER_SRC, "rb") as src, open(cls.lexer, "wb") as out:
            subprocess.run([str(COMPILER)], stdin=src, stdout=out,
                           check=True)
        cls.lexer.chmod(0o755)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def lex(self, source):
        path = Path(self.tmp.name) / "case.zp"
        path.write_text(source)
        result = subprocess.run([str(self.lexer), str(path)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines()

    def test_indent_dedent_newline(self):
        self.assertEqual(
            self.lex("x = 1\nif x:\n    x += 2\n    print(x)\n"
                     "print(x)\n"),
            ["NAME x", "SYM =", "INT 1", "NEWLINE",
             "NAME if", "NAME x", "SYM :", "NEWLINE",
             "INDENT", "NAME x", "SYM +=", "INT 2", "NEWLINE",
             "NAME print", "SYM (", "NAME x", "SYM )", "NEWLINE",
             "DEDENT", "NAME print", "SYM (", "NAME x", "SYM )",
             "NEWLINE"])

    def test_nested_dedent_at_eof_without_final_newline(self):
        self.assertEqual(
            self.lex("def f():\n    if 1:\n        return 1"),
            ["NAME def", "NAME f", "SYM (", "SYM )", "SYM :",
             "NEWLINE", "INDENT", "NAME if", "INT 1", "SYM :",
             "NEWLINE", "INDENT", "NAME return", "INT 1",
             "NEWLINE", "DEDENT", "DEDENT"])

    def test_blank_and_comment_lines_produce_nothing(self):
        self.assertEqual(
            self.lex("# heading\n\nx = 1  # set x\n\n    # note\n"
                     "print(x)\n"),
            ["NAME x", "SYM =", "INT 1", "NEWLINE",
             "NAME print", "SYM (", "NAME x", "SYM )", "NEWLINE"])

    def test_augmented_operators_are_single_tokens(self):
        self.assertEqual(
            self.lex("x += 1\nx -= 1\nx *= 2\nx /= 2\nx %= 2\n"),
            ["NAME x", "SYM +=", "INT 1", "NEWLINE",
             "NAME x", "SYM -=", "INT 1", "NEWLINE",
             "NAME x", "SYM *=", "INT 2", "NEWLINE",
             "NAME x", "SYM /=", "INT 2", "NEWLINE",
             "NAME x", "SYM %=", "INT 2", "NEWLINE"])

    def test_spaced_augmented_operator_stays_split(self):
        # `x + = 1` is an error in ZandP; the lexer must not
        # glue it into +=.
        self.assertIn("SYM +", self.lex("x + = 1\n"))

    def test_bad_indentation_is_an_error_token(self):
        self.assertIn("ERROR indentation",
                      self.lex("if 1:\n  print(1)\n"))
        self.assertIn("ERROR indentation",
                      self.lex("if 1:\n        print(1)\n"))
        self.assertIn("ERROR indentation",
                      self.lex("if 1:\n\tprint(1)\n"))

    def test_unterminated_text_is_an_error_token(self):
        self.assertEqual(
            self.lex('print("abc)\n'),
            ["NAME print", "SYM (", "ERROR unterminated text",
             "NEWLINE"])

    def test_corpus_stays_well_formed(self):
        files = sorted(
            list((ROOT / "tests").rglob("*.zp"))
            + list((ROOT / "examples").glob("*.zp"))
            + list((ROOT / "src").rglob("*.zp")))
        self.assertGreater(len(files), 150)
        error_files = []
        for path in files:
            result = subprocess.run([str(self.lexer), str(path)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, str(path))
            tokens = result.stdout.splitlines()
            self.assertTrue(all(tokens), str(path))
            if any(t.startswith("ERROR") for t in tokens):
                error_files.append(path.name)
                continue
            self.assertEqual(tokens.count("INDENT"),
                             tokens.count("DEDENT"), str(path))
        # Only the two error-corpus files that are about exactly
        # this may produce ERROR tokens.
        self.assertEqual(sorted(error_files),
                         ["bad_indentation.zp",
                          "unterminated_string.zp"])


if __name__ == "__main__":
    unittest.main()
