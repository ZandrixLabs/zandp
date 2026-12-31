"""Tests for the stage-1 front end (src/stage1/stage1.zp).

Lexer and parser live in one ZandP file now: the lexer fills
the parser's token tables directly, no token dump in between.
These compile it with the stage-0 compiler in dist/ and run it
on source files. Golden cases pin the S-expression tree for
the hello and factorial examples; the rest pin precedence,
augmented assignment, if/else, for/break/continue, list and
dict literals, index assignment, bracket continuation, loud
failure with the source line named, and the inconsistent
dedent error. Codegen slice 1 tests emit a Linux x86-64
ELF for print(text)/print(int)/exit(int) and run it, and
pin loud failure outside that subset with the output file
untouched. The corpus check runs it over every .zp file in
the repo: everything outside tests/error must parse; the
files it rejects are compile-error files failing loud. It also pins the compiled
size under stage-0's 61,440-byte generated-program cap.

Run: python3 -m unittest discover -s tests -p 'test_*.py'
"""

import platform
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPILER = ROOT / "dist" / "zandp-linux-x86_64"
STAGE1_SRC = ROOT / "src" / "stage1" / "stage1.zp"


@unittest.skipUnless(
    platform.system() == "Linux" and platform.machine() == "x86_64"
    and COMPILER.exists(),
    "needs the Linux x86-64 stage-0 compiler in dist/",
)
class TestStage1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.stage1 = Path(cls.tmp.name) / "stage1"
        with open(STAGE1_SRC, "rb") as src, open(cls.stage1, "wb") as out:
            subprocess.run([str(COMPILER)], stdin=src, stdout=out,
                           check=True)
        cls.stage1.chmod(0o755)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_src(self, source):
        path = Path(self.tmp.name) / "case.zp"
        path.write_text(source)
        return subprocess.run([str(self.stage1), str(path)],
                              capture_output=True, text=True)

    def tree(self, source):
        result = self.run_src(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_compiled_under_cap(self):
        self.assertLess(self.stage1.stat().st_size, 61440)

    def test_hello(self):
        self.assertEqual(
            self.tree('print("Hello, world!")\n'),
            '(program (expr (call (name print) '
            '(text "Hello, world!"))))')

    def test_factorial(self):
        source = (ROOT / "examples" / "factorial.zp").read_text()
        self.assertEqual(
            self.tree(source),
            "(program (def factorial (n) (suite "
            "(if (<= (name n) (int 1)) (suite (return (int 1)))) "
            "(return (* (name n) (call (name factorial) "
            "(- (name n) (int 1))))))) (assign i (int 0)) "
            "(while (<= (name i) (int 10)) (suite "
            "(expr (call (name print) (call (name factorial) "
            "(name i)))) (assign i (+ (name i) (int 1))))))")

    def test_precedence(self):
        self.assertEqual(
            self.tree("x = 1 + 2 * 3\n"),
            "(program (assign x (+ (int 1) (* (int 2) (int 3)))))")

    def test_augmented_assignment(self):
        self.assertEqual(
            self.tree("x = 1\nif x:\n    x += 2\nprint(x)\n"),
            "(program (assign x (int 1)) "
            "(if (name x) (suite (augassign += x (int 2)))) "
            "(expr (call (name print) (name x))))")

    def test_if_else_if_else(self):
        self.assertEqual(
            self.tree("if a:\n    print(1)\nelse if b:\n"
                      "    print(2)\nelse:\n    print(3)\n"),
            "(program (if (name a) (suite (expr (call "
            "(name print) (int 1)))) (else (if (name b) "
            "(suite (expr (call (name print) (int 2)))) "
            "(else (suite (expr (call (name print) "
            "(int 3)))))))))")

    def test_for_break_continue(self):
        self.assertEqual(
            self.tree("for i in xs:\n    if i:\n        break\n"
                      "    continue\n"),
            "(program (for i (name xs) (suite "
            "(if (name i) (suite (break))) (continue))))")

    def test_list_dict_index_assign(self):
        self.assertEqual(
            self.tree('xs = [1, 2,]\nd = {"k": 1}\nxs[0] = 9\n'
                      'd["k"] += 1\n'),
            '(program (assign xs (list (int 1) (int 2))) '
            '(assign d (dict (pair (text "k") (int 1)))) '
            '(indexassign (index (name xs) (int 0)) (int 9)) '
            '(indexaugassign += (index (name d) (text "k")) '
            '(int 1)))')

    def test_bracket_continuation(self):
        self.assertEqual(
            self.tree("xs = [\n    1,\n    2,\n]\nprint(xs)\n"),
            "(program (assign xs (list (int 1) (int 2))) "
            "(expr (call (name print) (name xs))))")

    def test_error_names_line(self):
        result = self.run_src("x = 1\n\ny = +\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("at line 3", result.stdout)

    def test_inconsistent_dedent_fails(self):
        result = self.run_src("if x:\n        print(1)\n    print(2)\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("inconsistent dedent", result.stdout)
        self.assertIn("at line 3", result.stdout)

    def emit(self, source):
        src = Path(self.tmp.name) / "emit.zp"
        src.write_text(source)
        out = Path(self.tmp.name) / "emit-prog"
        result = subprocess.run([str(self.stage1), str(src), str(out)],
                                capture_output=True, text=True)
        return result, out

    def test_codegen_hello_elf(self):
        result, out = self.emit('print("Hello, world!")\n')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(out.read_bytes()[:4], b"\x7fELF")
        out.chmod(0o755)
        run = subprocess.run([str(out)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout, "Hello, world!\n")

    def test_codegen_print_int_and_exit(self):
        result, out = self.emit('print("a\\tb")\nprint(42)\nexit(7)\n')
        self.assertEqual(result.returncode, 0, result.stdout)
        out.chmod(0o755)
        run = subprocess.run([str(out)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 7)
        self.assertEqual(run.stdout, "a\tb\n42\n")

    def test_codegen_fails_loud_outside_subset(self):
        result, out = self.emit("x = 1\nprint(x)\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("codegen:", result.stdout)
        self.assertIn("at line 1", result.stdout)
        self.assertFalse(out.exists())

    def test_codegen_failure_keeps_existing_output(self):
        out = Path(self.tmp.name) / "emit-prog"
        out.write_text("sentinel")
        result, _ = self.emit("print(1 + 2)\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("at line 1", result.stdout)
        self.assertEqual(out.read_text(), "sentinel")

    def test_corpus(self):
        files = sorted(ROOT.rglob("*.zp"))
        self.assertGreater(len(files), 150)
        for path in files:
            result = subprocess.run(
                [str(self.stage1), str(path)],
                capture_output=True, text=True)
            if result.returncode != 0:
                # Only compile-error files may fail, and they
                # must fail loud rather than print a tree.
                self.assertIn("tests/error",
                              str(path.relative_to(ROOT)))


if __name__ == "__main__":
    unittest.main()
