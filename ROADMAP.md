# Roadmap

ZandP is an alternative to Rust, C, C++, Go, and Python: Python-like
syntax with the features of all five in one language. Readable like
Python, direct like C, structured like C++, safe where you ask for it
like Rust, and simple to deploy like Go — one static binary, no runtime
to install.

We are building it from scratch. The stage-0 compiler is hand-encoded
machine code; no other language produced its bytes. The next big goal
is self-hosting: the ZandP compiler written in ZandP itself.

## Where we are

0.2.0 is the latest release. On the development branch: six native
compiler variants — Linux, Windows, and macOS on x86-64 and ARM64,
named `zandp-<os>-<arch>` — plus 0.3.0 control flow and the first
0.4.0 increments: text values, integer lists, dictionaries, and
`input()` with `int()` conversion. The language itself is still
small: integers, text, lists, dictionaries, variables, if/else,
while, functions with recursion.

## To self-hosting

Only what writing the compiler in ZandP needs, in order:

- 0.3.0, control flow: `else if` (parentheses around conditions
  optional), `and`/`or`/`not`, `True`/`False`, `break`/`continue`,
  `for i in range(...)`, augmented assignment, line numbers in errors.
  Done on the development branch, tested on every variant we can run;
  it ships with the next monthly release, not before.
- 0.4.0, data: text variables (first increment done on the
  development branch: literals as values, `len()`, concatenation,
  indexing, `ord()`, comparisons), integer lists (second increment
  done: literals, `len()`, indexing and index assignment,
  `append()`, `pop()`, aliasing), dictionaries (third increment
  done: text keys, `has()`, missing-key runtime error, insertion
  order with snapshot iteration), and `input()` with `int()`
  conversion (fourth increment done: one line at a time, empty
  text at EOF, strict parsing with a clean runtime error).
- 0.5.0, files: `read_file`, `write_file`, `write_bytes`, command-line
  `args`, `exit(code)`. That completes the toolkit a compiler needs.
- 0.6.0, stage-1: the compiler rewritten in ZandP, compiled by
  stage-0, verified against the full test suite, then compiled by
  itself. That bootstrap check is self-hosting proven.
- 1.0.0: stage-1 ships as the compiler for all six variants, language
  frozen for 1.x.

## After self-hosting

- 1.1.0, the C layer: pointers, `alloc`/`free`, byte access, bitwise
  operators.
- 1.2.0, the C++ layer: structs, classes, function pointers.
- 1.3.0, the Rust layer: optional memory-safety rules, no garbage
  collector.
- 1.4.0, the Go layer: lightweight tasks and channels.
- Cross-compiling returns as a `--target` flag after self-hosting.
  The templates for it stay in the compiler internals until then.
- Then floats, imports, a standard library, and the rest — each as a
  small tested increment, the same way everything here gets built.

Dates are not promised. Versions ship when their tests pass on every
variant we can run, and the release notes say plainly what was verified
where.
