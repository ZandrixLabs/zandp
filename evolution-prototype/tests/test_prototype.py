#!/usr/bin/env python3
"""Compile-and-run tests: every case builds a native binary and checks stdout,
or checks that a bad program is rejected with a named error."""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import compiler  # noqa: E402


def run(src):
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "prog")
        compiler.build(src, exe)
        r = subprocess.run([exe], capture_output=True, text=True, timeout=10)
        assert r.returncode == 0, r.stderr
        return r.stdout


class Runs(unittest.TestCase):
    def check(self, src, expected):
        self.assertEqual(run(src), expected)

    def test_show_text_and_whole(self):
        self.check('entry { show "hi" show 42 }', "hi\n42\n")

    def test_text_escapes(self):
        self.check(r'entry { show "a\tb" show "q\"q" }', 'a\tb\nq"q\n')

    def test_arithmetic_precedence(self):
        self.check("entry { show 2 + 3 * 4 show (2 + 3) * 4 show 17 / 5 "
                   "show 17 % 5 show -17 / 5 show -17 % 5 }",
                   "14\n20\n3\n2\n-3\n-2\n")

    def test_variables_set_grow_shrink(self):
        self.check("entry { hold x: whole be 10 set x to x + 1 grow x by 5 "
                   "shrink x by 3 show x }", "13\n")

    def test_inferred_type_and_shadowing(self):
        self.check("entry { hold x be 1 when yes { hold x be 2 show x } show x }",
                   "2\n1\n")

    def test_truth_show_and_logic(self):
        self.check("entry { hold ok: truth be yes show ok show not ok "
                   "show yes and no show yes or no }",
                   "yes\nno\nno\nyes\n")

    def test_comparisons(self):
        self.check("entry { show 1 < 2 show 2 <= 2 show 3 > 4 show 4 >= 5 "
                   "show 5 == 5 show 5 != 5 }",
                   "yes\nyes\nno\nno\nyes\nno\n")

    def test_short_circuit(self):
        # right side would divide by zero if evaluated
        self.check("entry { show no and 1 / 0 == 0 show yes or 1 / 0 == 0 }",
                   "no\nyes\n")

    def test_when_otherwise_chain(self):
        src = """shape grade takes (n: whole) yields whole {
                     when n >= 90 { hand 1 }
                     otherwise when n >= 50 { hand 2 }
                     otherwise { hand 3 }
                 }
                 entry { show grade(95) show grade(50) show grade(7) }"""
        self.check(src, "1\n2\n3\n")

    def test_function_multi_arg_forward_ref(self):
        src = """entry { show add3(1, 2, 3) }
                 shape add3 takes (a: whole, b: whole, c: whole) yields whole {
                     hand a + b + c
                 }"""
        self.check(src, "6\n")

    def test_recursion_fib_factorial(self):
        src = """shape fib takes (n: whole) yields whole {
                     when n < 2 { hand n }
                     hand fib(n - 1) + fib(n - 2)
                 }
                 shape fact takes (n: whole) yields whole {
                     when n <= 1 { hand 1 }
                     hand n * fact(n - 1)
                 }
                 entry { show fib(15) show fact(10) }"""
        self.check(src, "610\n3628800\n")

    def test_yields_nothing_and_bare_hand(self):
        src = """shape greet takes (n: whole) yields nothing {
                     when n <= 0 { hand }
                     show n
                 }
                 entry { greet(0) greet(7) }"""
        self.check(src, "7\n")

    def test_repeat_while(self):
        self.check("entry { hold i be 0 hold s be 0 "
                   "repeat while i < 100 { grow i by 1 grow s by i } show s }",
                   "5050\n")

    def test_sweep_through_upto_step(self):
        self.check("entry { sweep i from 1 through 3 { show i } "
                   "sweep j from 0 upto 3 { show j } "
                   "sweep k from 0 through 10 step 5 { show k } }",
                   "1\n2\n3\n0\n1\n2\n0\n5\n10\n")

    def test_sweep_bounds_evaluated_once(self):
        # changing n inside must not extend the sweep
        self.check("entry { hold n be 3 sweep i from 1 through n { "
                   "set n to 99 show i } }", "1\n2\n3\n")

    def test_leave_and_skip(self):
        self.check("entry { sweep i from 1 through 10 { "
                   "when i == 3 { skip } when i == 5 { leave } show i } }",
                   "1\n2\n4\n")

    def test_nested_loops_and_calls(self):
        src = """shape square takes (n: whole) yields whole { hand n * n }
                 entry { hold s be 0
                     sweep i from 1 through 4 {
                         sweep j from 1 through 4 { grow s by square(i) }
                     }
                     show s }"""
        self.check(src, "120\n")  # 4 * (1+4+9+16)

    def test_negative_and_int_min_print(self):
        self.check("entry { show 0 - 9223372036854775807 - 1 show -5 }",
                   "-9223372036854775808\n-5\n")

    def test_comments_and_semicolons(self):
        self.check("// note\nentry { show 1; show 2 } // tail", "1\n2\n")

    def test_six_args(self):
        src = """shape sum6 takes (a: whole, b: whole, c: whole, d: whole,
                                   e: whole, f: whole) yields whole {
                     hand a + b + c + d + e + f
                 }
                 entry { show sum6(1, 2, 3, 4, 5, 6) }"""
        self.check(src, "21\n")


class Rejects(unittest.TestCase):
    def bad(self, src, fragment):
        with self.assertRaises(compiler.CompileError) as cm:
            compiler.compile_source(src)
        self.assertIn(fragment, str(cm.exception))

    def test_unknown_name(self):
        self.bad("entry { show missing }", "unknown name 'missing'")

    def test_unknown_shape(self):
        self.bad("entry { show nope(1) }", "unknown shape 'nope'")

    def test_wrong_arity(self):
        self.bad("shape f takes (a: whole) yields whole { hand a } "
                 "entry { show f(1, 2) }", "takes 1 argument")

    def test_type_mismatch_hold(self):
        self.bad("entry { hold x: whole be yes }", "declared whole but value is truth")

    def test_type_mismatch_arg(self):
        self.bad("shape f takes (a: whole) yields whole { hand a } "
                 "entry { show f(yes) }", "needs whole, got truth")

    def test_condition_must_be_truth(self):
        self.bad("entry { when 1 { show 1 } }", "when condition needs truth")

    def test_arithmetic_on_truth(self):
        self.bad("entry { show yes + 1 }", "needs whole, got truth")

    def test_missing_hand_path(self):
        self.bad("shape f takes (a: whole) yields whole { when a > 0 { hand a } } "
                 "entry { show f(1) }", "without 'hand'")

    def test_hand_in_entry(self):
        self.bad("entry { hand 1 }", "not allowed in entry")

    def test_duplicate_hold_same_block(self):
        self.bad("entry { hold x be 1 hold x be 2 }", "already held")

    def test_duplicate_shape(self):
        self.bad("shape f takes () yields nothing { } "
                 "shape f takes () yields nothing { } entry { }", "duplicate shape")

    def test_leave_outside_loop(self):
        self.bad("entry { leave }", "outside a loop")

    def test_no_entry(self):
        self.bad("shape f takes () yields nothing { }", "no entry block")

    def test_bare_equals_helpful_error(self):
        self.bad("entry { hold x = 1 }", "bare '=' is not used")

    def test_chained_comparison(self):
        self.bad("entry { show 1 < 2 < 3 }", "do not chain")

    def test_scope_ends_at_block(self):
        self.bad("entry { when yes { hold x be 1 } show x }", "unknown name 'x'")

    def test_unterminated_text(self):
        self.bad('entry { show "abc }', "unterminated text")

    def test_show_nothing(self):
        self.bad("shape f takes () yields nothing { } entry { show f() }",
                 "yields nothing")


if __name__ == "__main__":
    unittest.main(verbosity=2)
