"""Tests for the stage-1 parser (src/stage1/parser.zp).

The parser is written in ZandP, so these compile it with the
stage-0 compiler in dist/ and run it over lexer token dumps
(KIND text per line). Golden cases pin the S-expression tree
for the hello and factorial examples; the rest pin precedence,
augmented assignment, if/else, for/break/continue, list and
dict literals, index assignment, and loud failure. Token
dumps may carry the source line before the kind, as the
lexer now prints; errors name that line. Dumps without a
line still parse and report the line as unknown.

Run: python3 -m unittest discover -s tests -p 'test_*.py'
"""

import platform
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPILER = ROOT / "dist" / "zandp-linux-x86_64"
PARSER_SRC = ROOT / "src" / "stage1" / "parser.zp"

HELLO_TOKENS = """NAME print
SYM (
TEXT "Hello, world!"
SYM )
NEWLINE
"""

FACTORIAL_TOKENS = """NAME def
NAME factorial
SYM (
NAME n
SYM )
SYM :
NEWLINE
INDENT
NAME if
NAME n
SYM <=
INT 1
SYM :
NEWLINE
INDENT
NAME return
INT 1
NEWLINE
DEDENT
NAME return
NAME n
SYM *
NAME factorial
SYM (
NAME n
SYM -
INT 1
SYM )
NEWLINE
DEDENT
NAME i
SYM =
INT 0
NEWLINE
NAME while
NAME i
SYM <=
INT 10
SYM :
NEWLINE
INDENT
NAME print
SYM (
NAME factorial
SYM (
NAME i
SYM )
SYM )
NEWLINE
NAME i
SYM =
NAME i
SYM +
INT 1
NEWLINE
DEDENT
"""


@unittest.skipUnless(
    platform.system() == "Linux" and platform.machine() == "x86_64"
    and COMPILER.exists(),
    "needs the Linux x86-64 stage-0 compiler in dist/",
)
class TestStage1Parser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.parser = Path(cls.tmp.name) / "parser"
        with open(PARSER_SRC, "rb") as src, open(cls.parser, "wb") as out:
            subprocess.run([str(COMPILER)], stdin=src, stdout=out,
                           check=True)
        cls.parser.chmod(0o755)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def parse(self, tokens):
        path = Path(self.tmp.name) / "case.tokens"
        path.write_text(tokens)
        return subprocess.run([str(self.parser), str(path)],
                              capture_output=True, text=True)

    def tree(self, tokens):
        result = self.parse(tokens)
        self.assertEqual(result.returncode, 0, result.stdout)
        return result.stdout.strip()

    def test_hello_tree(self):
        self.assertEqual(
            self.tree(HELLO_TOKENS),
            '(program (expr (call (name print) '
            '(text "Hello, world!"))))')

    def test_factorial_tree(self):
        self.assertEqual(
            self.tree(FACTORIAL_TOKENS),
            "(program (def factorial (n) (suite "
            "(if (<= (name n) (int 1)) (suite (return (int 1)))) "
            "(return (* (name n) (call (name factorial) "
            "(- (name n) (int 1))))))) "
            "(assign i (int 0)) "
            "(while (<= (name i) (int 10)) (suite "
            "(expr (call (name print) "
            "(call (name factorial) (name i)))) "
            "(assign i (+ (name i) (int 1))))))")

    def test_precedence(self):
        self.assertEqual(
            self.tree("NAME x\nSYM =\nINT 1\nSYM +\nINT 2\n"
                      "SYM *\nINT 3\nNEWLINE\n"),
            "(program (assign x (+ (int 1) (* (int 2) (int 3)))))")

    def test_augmented_assignment(self):
        self.assertEqual(
            self.tree("NAME x\nSYM +=\nINT 5\nNEWLINE\n"),
            "(program (augassign += x (int 5)))")

    def test_if_else(self):
        self.assertEqual(
            self.tree(
                "NAME if\nNAME x\nSYM :\nNEWLINE\nINDENT\n"
                "NAME print\nSYM (\nINT 1\nSYM )\nNEWLINE\nDEDENT\n"
                "NAME else\nSYM :\nNEWLINE\nINDENT\n"
                "NAME print\nSYM (\nINT 2\nSYM )\nNEWLINE\nDEDENT\n"),
            "(program (if (name x) "
            "(suite (expr (call (name print) (int 1)))) "
            "(else (suite (expr (call (name print) (int 2)))))))")

    def test_bad_expression_fails_loud(self):
        result = self.parse("NAME x\nSYM =\nSYM +\nNEWLINE\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected atom at line unknown, token 2",
                      result.stdout)

    def test_missing_newline_fails_loud(self):
        result = self.parse("NAME x\nSYM =\nINT 1\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected NEWLINE at line unknown, token 3",
                      result.stdout)

    def test_for_break_continue(self):
        self.assertEqual(
            self.tree(
                "NAME for\nNAME x\nNAME in\nNAME xs\nSYM :\n"
                "NEWLINE\nINDENT\nNAME if\nNAME x\nSYM ==\nINT 2\n"
                "SYM :\nNEWLINE\nINDENT\nNAME break\nNEWLINE\n"
                "DEDENT\nNAME continue\nNEWLINE\nDEDENT\n"),
            "(program (for x (name xs) (suite "
            "(if (== (name x) (int 2)) (suite (break))) "
            "(continue))))")

    def test_list_and_dict_literals(self):
        self.assertEqual(
            self.tree(
                "NAME xs\nSYM =\nSYM [\nINT 1\nSYM ,\nINT 2\n"
                "SYM ,\nSYM ]\nNEWLINE\n"
                "NAME d\nSYM =\nSYM {\nTEXT \"a\"\nSYM :\nINT 1\n"
                "SYM ,\nTEXT \"b\"\nSYM :\nSYM [\nSYM ]\nSYM }\n"
                "NEWLINE\nNAME e\nSYM =\nSYM {\nSYM }\nNEWLINE\n"),
            '(program (assign xs (list (int 1) (int 2))) '
            '(assign d (dict (pair (text "a") (int 1)) '
            '(pair (text "b") (list)))) '
            '(assign e (dict)))')

    def test_index_assignment(self):
        self.assertEqual(
            self.tree(
                "NAME xs\nSYM [\nINT 0\nSYM ]\nSYM =\nINT 9\n"
                "NEWLINE\nNAME d\nSYM [\nTEXT \"k\"\nSYM ]\n"
                "SYM +=\nINT 1\nNEWLINE\n"),
            '(program (indexassign (index (name xs) (int 0)) '
            '(int 9)) (indexaugassign += '
            '(index (name d) (text "k")) (int 1)))')

    def test_bad_assignment_target_fails_loud(self):
        result = self.parse(
            "NAME f\nSYM (\nSYM )\nSYM =\nINT 1\nNEWLINE\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected assignment target", result.stdout)

    def test_for_missing_in_fails_loud(self):
        result = self.parse(
            "NAME for\nNAME x\nNAME xs\nSYM :\nNEWLINE\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected NAME in at line unknown, token 2",
                      result.stdout)

    def test_break_as_variable_fails_loud(self):
        result = self.parse("NAME break\nSYM =\nINT 5\nNEWLINE\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected NEWLINE at line unknown, token 1",
                      result.stdout)

    def test_line_numbered_dump_parses(self):
        self.assertEqual(
            self.tree("3 NAME x\n3 SYM =\n3 INT 1\n3 NEWLINE\n"
                      "5 NAME print\n5 SYM (\n5 NAME x\n5 SYM )\n"
                      "5 NEWLINE\n"),
            "(program (assign x (int 1)) "
            "(expr (call (name print) (name x))))")

    def test_error_names_source_line(self):
        # Blank lines in the source mean y is on line 4; the
        # parser error must say so, not just the token index.
        result = self.parse(
            "1 NAME x\n1 SYM =\n1 INT 1\n1 NEWLINE\n"
            "4 NAME y\n4 SYM =\n4 SYM +\n4 NEWLINE\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected atom at line 4, token 6",
                      result.stdout)

    def test_error_at_eof_names_last_line(self):
        result = self.parse("7 NAME x\n7 SYM =\n7 INT 1\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected NEWLINE at line 7, token 3",
                      result.stdout)


if __name__ == "__main__":
    unittest.main()
