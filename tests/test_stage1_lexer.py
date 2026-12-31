"""Tests for the stage-1 lexer (src/stage1/lexer.zp).

The lexer is written in ZandP, so these compile it with the
stage-0 compiler in dist/ and run it. Golden cases pin the
token stream, including the 1-based source line each token
starts on, for indentation, newlines, bracket continuation,
and augmented assignment; the corpus check runs it over
every .zp file in the repo and checks the stream stays
well formed and its line numbers never go backwards.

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

    def lex_raw(self, source):
        path = Path(self.tmp.name) / "case.zp"
        path.write_text(source)
        return subprocess.run([str(self.lexer), str(path)],
                              capture_output=True, text=True)

    def lex(self, source):
        result = self.lex_raw(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines()

    def test_indent_dedent_newline(self):
        self.assertEqual(
            self.lex("x = 1\nif x:\n    x += 2\n    print(x)\n"
                     "print(x)\n"),
            ["1 NAME x", "1 SYM =", "1 INT 1", "1 NEWLINE",
             "2 NAME if", "2 NAME x", "2 SYM :", "2 NEWLINE",
             "3 INDENT", "3 NAME x", "3 SYM +=", "3 INT 2",
             "3 NEWLINE",
             "4 NAME print", "4 SYM (", "4 NAME x", "4 SYM )",
             "4 NEWLINE",
             "5 DEDENT", "5 NAME print", "5 SYM (", "5 NAME x",
             "5 SYM )", "5 NEWLINE"])

    def test_nested_dedent_at_eof_without_final_newline(self):
        # The NEWLINE and DEDENTs emitted at end of file carry
        # the last token's line (3), not a line past the end.
        self.assertEqual(
            self.lex("def f():\n    if 1:\n        return 1"),
            ["1 NAME def", "1 NAME f", "1 SYM (", "1 SYM )",
             "1 SYM :", "1 NEWLINE", "2 INDENT", "2 NAME if",
             "2 INT 1", "2 SYM :", "2 NEWLINE", "3 INDENT",
             "3 NAME return", "3 INT 1", "3 NEWLINE",
             "3 DEDENT", "3 DEDENT"])

    def test_blank_and_comment_lines_produce_nothing(self):
        # They still advance the line counter: x is on line 3
        # and print on line 6 of this source.
        self.assertEqual(
            self.lex("# heading\n\nx = 1  # set x\n\n    # note\n"
                     "print(x)\n"),
            ["3 NAME x", "3 SYM =", "3 INT 1", "3 NEWLINE",
             "6 NAME print", "6 SYM (", "6 NAME x", "6 SYM )",
             "6 NEWLINE"])

    def test_bracket_continuation_lines(self):
        # Hand-checked: the list opens on line 2 and its items
        # sit on lines 2, 3 and 4; the NEWLINE that ends the
        # statement is line 4's, and print is on line 5.
        self.assertEqual(
            self.lex("if 1:\n    xs = [1,\n          2,\n"
                     "          3]\n    print(xs)\n"),
            ["1 NAME if", "1 INT 1", "1 SYM :", "1 NEWLINE",
             "2 INDENT", "2 NAME xs", "2 SYM =", "2 SYM [",
             "2 INT 1", "2 SYM ,", "3 INT 2", "3 SYM ,",
             "4 INT 3", "4 SYM ]", "4 NEWLINE",
             "5 NAME print", "5 SYM (", "5 NAME xs", "5 SYM )",
             "5 NEWLINE", "5 DEDENT"])

    def test_multiline_text_keeps_start_line(self):
        # A literal newline inside TEXT is printed as \n so the
        # token stays on one dump line, tagged with the line
        # the text starts on; the closing paren is on line 2.
        self.assertEqual(
            self.lex('print("abc\ndef")\nx = 2\n'),
            ["1 NAME print", "1 SYM (", '1 TEXT "abc\\ndef"',
             "2 SYM )", "2 NEWLINE",
             "3 NAME x", "3 SYM =", "3 INT 2", "3 NEWLINE"])

    def test_augmented_operators_are_single_tokens(self):
        self.assertEqual(
            self.lex("x += 1\nx -= 1\nx *= 2\nx /= 2\nx %= 2\n"),
            ["1 NAME x", "1 SYM +=", "1 INT 1", "1 NEWLINE",
             "2 NAME x", "2 SYM -=", "2 INT 1", "2 NEWLINE",
             "3 NAME x", "3 SYM *=", "3 INT 2", "3 NEWLINE",
             "4 NAME x", "4 SYM /=", "4 INT 2", "4 NEWLINE",
             "5 NAME x", "5 SYM %=", "5 INT 2", "5 NEWLINE"])

    def test_spaced_augmented_operator_stays_split(self):
        # `x + = 1` is an error in ZandP; the lexer must not
        # glue it into +=.
        self.assertIn("1 SYM +", self.lex("x + = 1\n"))

    def test_inconsistent_dedent_fails_loud_with_line(self):
        result = self.lex_raw("if 1:\n    print(1)\n  print(2)\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("inconsistent dedent to 2 at line 3",
                      result.stdout)

    def test_unterminated_text_stays_one_token(self):
        self.assertEqual(
            self.lex('print("abc)\n'),
            ["1 NAME print", "1 SYM (", '1 TEXT "abc)\\n',
             "1 NEWLINE"])

    def test_corpus_stays_well_formed(self):
        files = sorted(
            list((ROOT / "tests").rglob("*.zp"))
            + list((ROOT / "examples").glob("*.zp"))
            + list((ROOT / "src").rglob("*.zp")))
        self.assertGreater(len(files), 150)
        for path in files:
            result = subprocess.run([str(self.lexer), str(path)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, str(path))
            tokens = result.stdout.splitlines()
            self.assertTrue(all(tokens), str(path))
            lines = []
            kinds = []
            for token in tokens:
                number, _, rest = token.partition(" ")
                self.assertTrue(number.isdigit(), (str(path), token))
                lines.append(int(number))
                kinds.append(rest.split(" ", 1)[0])
            self.assertEqual(lines, sorted(lines), str(path))
            self.assertEqual(kinds.count("INDENT"),
                             kinds.count("DEDENT"), str(path))


if __name__ == "__main__":
    unittest.main()
