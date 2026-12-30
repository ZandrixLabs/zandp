# ZandP tests

Each `.zp` file in this directory is a test program, and the matching
`.expected` file holds its exact expected standard output. A test passes
when the program compiles, runs with exit code 0, and prints exactly what
the `.expected` file contains. A language program that ends with a
non-zero code on purpose (an `exit()` test) records that code as a
number in a matching `.expected_exit` file instead. A matching `.stdin` file, when present,
is fed to the program when it runs; without one the program reads from
`/dev/null`, so `input()` sees end of input. A matching `.args` file,
when present, holds whitespace-separated words passed as the
program's command-line arguments, for `args()` tests. A few language
tests write files; they use `zandp-test-*.txt` names in the working
directory (gitignored) and read them back in the same program.

The programs in `error/` are the opposite: each one is invalid, and
compiling it must fail with exit code 1, nothing on stdout, and
stderr exactly matching the matching `.expected_error` file, line
number included. The matching `.expected_exit` file records that
expectation in words. The error cases are:

- `syntax_error.zp` — an incomplete assignment
- `undefined_function.zp` — a call to a function that was never defined
- `bad_indentation.zp` — a block indented by 2 spaces instead of 4
- `return_outside_function.zp` — `return` at the top level
- `wrong_arg_count.zp` — a call with too many arguments
- `unterminated_string.zp` — a text literal with no closing quote
- `elif_not_supported.zp` — `elif` instead of `else if`
- `and_missing_operand.zp` — `x = 1 and` with nothing after it
- `or_missing_operand.zp` — `x = 1 or` with nothing after it
- `not_missing_operand.zp` — `print(not)` with nothing after it
- `and_as_variable.zp` — `and` used as a value; it's a reserved word
- `true_as_variable.zp` / `false_as_variable.zp` — assigning to `True`/`False`
- `break_outside_loop.zp` / `continue_outside_loop.zp` — outside any loop
- `break_after_loop.zp` — after the loop has ended, still an error
- `break_as_variable.zp` — `break` is a reserved word
- `for_missing_in.zp` / `for_missing_colon.zp` — malformed `for`
- `dict_missing_close.zp` / `dict_missing_colon.zp` /
  `dict_missing_value.zp` — malformed dictionary literals
- `dict_for_missing_colon.zp` — dictionary `for` with no colon
- `has_one_arg.zp` / `has_three_args.zp` — `has` takes exactly
  two arguments
- `for_no_args.zp` / `for_too_many_args.zp` — `range` takes 1 to 3 arguments
- `range_as_variable.zp` — `range` is a reserved word
- `aug_missing_operand.zp` / `aug_bad_operator.zp` / `aug_chained.zp` — malformed `+=`
- `aug_true.zp` — augmented assignment to `True`
- `list_missing_close.zp` — a list literal with no closing `]`
- `append_one_arg.zp` / `append_three_args.zp` — `append` takes
  exactly two arguments
- `pop_two_args.zp` — `pop` takes exactly one
- `input_prompt_arg.zp` / `input_one_arg.zp` — `input` takes no
  arguments; there is no prompt argument
- `int_no_args.zp` / `int_two_args.zp` — `int` takes exactly one
- `chr_no_args.zp` / `chr_two_args.zp`, `str_no_args.zp` /
  `str_two_args.zp` — `chr` and `str` take exactly one
- `substr_two_args.zp` / `substr_four_args.zp` — `substr` takes
  exactly three
- `exit_no_args.zp` / `exit_two_args.zp` — `exit` takes exactly one
- `file_exists_no_args.zp` / `file_exists_two_args.zp` —
  `file_exists` takes exactly one
- `error_line_deep.zp` / `error_line_in_function.zp` — the reported line
  number counts comments, blank lines, and function bodies correctly

The programs in `runtime/` compile fine and then must fail when
run: exit code 1, stderr exactly matching the matching
`.expected_error` file. Those cover the text, list, and
dictionary runtime errors so far — index out of bounds (text and
list, read and write, negative included), text plus integer,
`len()` of an integer, popping an empty list, appending text to
a list or anything to an integer, printing a list or dictionary,
list plus list, dictionary plus dictionary, ordering lists or
dictionaries, assigning text into a list, a missing dictionary
key, non-text dictionary keys (literal, read, and write), `has()`
on a non-dictionary or with a non-text key, `for` over a list
or an integer, and `int()` of text that is not a number (empty,
a bare sign, junk after the digits, out of the 64-bit range, and
`int(input())` at end of input or on a non-numeric line, fed
through `.stdin` files), `int()` of a list or a dictionary,
`chr()` outside 0-255 or of text, `str()` of a list,
`substr()` with a non-text first argument or non-integer start
or count, `exit()` of text or with a code outside 0-255, and
`file_exists()` of an integer.

The language programs include dictionary coverage
(`dict_basics`, `dict_values`, `dict_iteration`,
`dict_truthiness_compare`, `dict_growth`), `for_print_text`, a
regression test for printing text and assigning through an index
inside loops, and `input_dict`, which stores `input()` and
`int(input())` in a dictionary and iterates its keys.
`chr_str_substr` covers the three text builtins, clamping
included, and using their names as ordinary variables.
`exit_zero` and `exit_code` cover `exit()`: output before the
call, nothing after it, and the exit code itself (3, recorded in
`exit_code.expected_exit`, reached through an expression).
`file_exists` covers an existing path (`.`), a missing one, the
empty path, use in a condition and as a statement, and the name
as an ordinary variable without parentheses. `file_io` covers
write/read round-trip, truncation, and empty files; `write_bytes`
covers raw bytes including 0 and 255; `args` and `args_none` cover
the argument list with and without arguments. The runtime cases
add a missing `read_file`, a bad `write_file` directory, an
out-of-range byte, and appending to the `args()` list.

Run everything with:

```
tests/run_tests.sh
```

The script takes the compiler path as its first argument and defaults to
`../dist/zandp-linux-x86_64` relative to this
directory, so `tests/run_tests.sh ./zandp` works from the repository
root too. It prints a pass/fail line per test,
a summary count, and exits non-zero if anything failed.

`tests/run_variants_tests.sh` runs the same suite through each of
the six native variants in `dist/` where a runner exists here:
Linux x86-64 natively, Linux ARM64 under qemu-aarch64, Windows
x86-64 under Wine. macOS x86-64, macOS ARM64, and Windows ARM64 are
checked structurally only there — no Mac here, and Wine on x86-64
cannot run ARM64 PE files.
