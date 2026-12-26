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

0.3.0 is the latest release: control flow and the six native
compiler variants — Linux, Windows, and macOS on x86-64 and ARM64,
named `zandp-<os>-<arch>`. On the development branch, unreleased,
are all five 0.4.0 increments: text values, integer lists,
dictionaries, `input()` with `int()` conversion, and
`chr()`/`str()`/`substr()`. Next is 0.5.0, files, and its first
increment, `exit(code)`, is done on the development branch and
unreleased. The language
itself is still small: integers, text, lists, dictionaries,
variables, if/else, while, functions with recursion.

## To self-hosting

Only what writing the compiler in ZandP needs, in order:

- 0.3.0, control flow: `else if` (parentheses around conditions
  optional), `and`/`or`/`not`, `True`/`False`, `break`/`continue`,
  `for i in range(...)`, augmented assignment, line numbers in errors.
  Done and released in 0.3.0, the latest release.
- 0.4.0, data: text variables (first increment done on the
  development branch: literals as values, `len()`, concatenation,
  indexing, `ord()`, comparisons), integer lists (second increment
  done: literals, `len()`, indexing and index assignment,
  `append()`, `pop()`, aliasing), dictionaries (third increment
  done: text keys, `has()`, missing-key runtime error, insertion
  order with snapshot iteration), and `input()` with `int()`
  conversion (fourth increment done: one line at a time, empty
  text at EOF, strict parsing with a clean runtime error), and
  `chr()`/`str()`/`substr()` (fifth increment done: one-byte text
  from a code, integers to decimal text, clamped slicing). All
  five increments are done on the development branch and
  unreleased; 153 tests, 153/153 on Linux x86-64 native for the
  fifth increment, with ARM64 and Windows not run for it and
  macOS x86-64/ARM64 and Windows ARM64 structural/unverified
  only.
- 0.5.0, files (in progress on the development branch,
  unreleased): `exit(code)` is done (first increment; ends the
  program at once with a code from 0 to 255, never returns; 160
  tests, 160/160 on Linux x86-64 native, ARM64 and Windows not
  run for it, macOS x86-64/ARM64 and Windows ARM64
  structural/unverified only). Still to come: `read_file`,
  `write_file`, `write_bytes`, `file_exists`, command-line
  `args`. That completes the toolkit a compiler needs.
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
