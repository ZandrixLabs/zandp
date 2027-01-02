"""Tests for the stage-1 front end (src/stage1/stage1.zp).

Lexer and parser live in one ZandP file now: the lexer fills
the parser's token tables directly, no token dump in between.
These compile it with the stage-0 compiler in dist/ and run it
on source files. Golden cases pin the S-expression tree for
the hello and factorial examples; the rest pin precedence,
augmented assignment, if/else, for/break/continue, list and
dict literals, index assignment, bracket continuation, loud
failure with the source line named, and the inconsistent
dedent error. Codegen tests emit a Linux x86-64 ELF for
the whole language and run it, pin loud failure for an
undefined function and for range() outside a for loop
with the output file untouched, and check equivalence
against the corpus: every tests/language program compiled
by stage-1 prints its .expected output (and exit code),
and every tests/runtime program fails with its expected
runtime error. The bootstrap test compiles stage1.zp with
stage-1, then compiles it again with the result, and pins
the two outputs byte-identical. The corpus check runs the
tree mode over every .zp file in the repo: everything
outside tests/error must parse; the files it rejects are
compile-error files failing loud. It also pins the
compiled size under stage-0's Linux x86-64 generated-
program cap of 0x3f000 bytes (258,048).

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
        self.assertLess(self.stage1.stat().st_size, 258048)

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

    def test_codegen_variables_and_functions(self):
        result, out = self.emit(
            "def fact(n):\n"
            "    if n <= 1:\n"
            "        return 1\n"
            "    return n * fact(n - 1)\n"
            "xs = [3, 1, 2]\n"
            "total = 0\n"
            "for i in range(len(xs)):\n"
            "    total += xs[i]\n"
            "print(fact(5) + total)\n")
        self.assertEqual(result.returncode, 0, result.stdout)
        out.chmod(0o755)
        run = subprocess.run([str(out)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout, "126\n")

    def test_codegen_fails_loud_undefined_function(self):
        result, out = self.emit("print(nope(1))\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("codegen:", result.stdout)
        self.assertIn("at line 1", result.stdout)
        self.assertFalse(out.exists())

    def test_codegen_failure_keeps_existing_output(self):
        out = Path(self.tmp.name) / "emit-prog"
        out.write_text("sentinel")
        result, _ = self.emit("x = range(3)\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("at line 1", result.stdout)
        self.assertEqual(out.read_text(), "sentinel")

    def compile_with_stage1(self, zp):
        out = Path(self.tmp.name) / "corpus-prog"
        result = subprocess.run(
            [str(self.stage1), str(zp), str(out)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0,
                         f"{zp}: {result.stdout}{result.stderr}")
        out.chmod(0o755)
        return out

    def test_language_corpus_equivalence(self):
        files = sorted((ROOT / "tests" / "language").glob("*.zp"))
        self.assertGreater(len(files), 50)
        for zp in files:
            out = self.compile_with_stage1(zp)
            stdin = zp.with_suffix(".stdin")
            args_file = zp.with_suffix(".args")
            args = (args_file.read_text().split()
                    if args_file.exists() else [])
            run = subprocess.run(
                [str(out)] + args,
                input=stdin.read_bytes() if stdin.exists() else b"",
                capture_output=True)
            exit_file = zp.with_suffix(".expected_exit")
            expected_exit = (int(exit_file.read_text())
                             if exit_file.exists() else 0)
            self.assertEqual(run.returncode, expected_exit, str(zp))
            self.assertEqual(
                run.stdout,
                zp.with_suffix(".expected").read_bytes(), str(zp))

    def test_runtime_corpus_equivalence(self):
        files = sorted((ROOT / "tests" / "runtime").glob("*.zp"))
        self.assertGreater(len(files), 40)
        for zp in files:
            out = self.compile_with_stage1(zp)
            stdin = zp.with_suffix(".stdin")
            run = subprocess.run(
                [str(out)],
                input=stdin.read_bytes() if stdin.exists() else b"",
                capture_output=True)
            self.assertEqual(run.returncode, 1, str(zp))
            self.assertIn(
                zp.with_suffix(".expected_error").read_bytes().strip(),
                run.stderr, str(zp))

    def test_bootstrap_byte_identical(self):
        gen2 = Path(self.tmp.name) / "stage1-gen2"
        result = subprocess.run(
            [str(self.stage1), str(STAGE1_SRC), str(gen2)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout)
        gen2.chmod(0o755)
        gen3 = Path(self.tmp.name) / "stage1-gen3"
        result = subprocess.run(
            [str(gen2), str(STAGE1_SRC), str(gen3)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(gen2.read_bytes(), gen3.read_bytes())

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
