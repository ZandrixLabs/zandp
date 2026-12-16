# ZandP tests

Each `.zp` file in this directory is a test program, and the matching
`.expected` file holds its exact expected standard output. A test passes
when the program compiles, runs with exit code 0, and prints exactly what
the `.expected` file contains.

The programs in `error/` are the opposite: each one is invalid, and
compiling it must fail with a non-zero exit code and a message on standard
error containing the word `error`. The matching `.expected_exit` file
records that expectation. The error cases are:

- `syntax_error.zp` — an incomplete assignment
- `undefined_function.zp` — a call to a function that was never defined
- `bad_indentation.zp` — a block indented by 2 spaces instead of 4
- `return_outside_function.zp` — `return` at the top level
- `wrong_arg_count.zp` — a call with too many arguments
- `unterminated_string.zp` — a text literal with no closing quote

Run everything with:

```
tests/run_tests.sh
```

The script takes the compiler path as its first argument and defaults to
`../zandp` relative to this directory, so `tests/run_tests.sh ./zandp`
works from the repository root too. It prints a pass/fail line per test,
a summary count, and exits non-zero if anything failed.
