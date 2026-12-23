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

0.2.0 is the latest release. Frozen for 0.3.0, unreleased until
Thursday 24 December 2026 at 10:00 Asia/Riyadh: six native compiler
variants — Linux, Windows, and macOS on x86-64 and ARM64, named
`zandp-<os>-<arch>` — plus control flow, text values, integer lists,
dictionaries, and `input()` with `int()` conversion. Scope decision
by Marcus Hale, CEO, 23 December 2026: ship the tested development
branch as 0.3.0 rather than the older pre-text subset. The language itself is still
small: integers, text, lists, dictionaries, variables, if/else,
while, functions with recursion.

## To self-hosting

Only what writing the compiler in ZandP needs, in order:

- 0.3.0 (frozen, unreleased until 24 December 2026 10:00
  Asia/Riyadh): control flow (`else if`, `and`/`or`/`not`,
  `True`/`False`, `break`/`continue`, `for i in range(...)`,
  augmented assignment, error line numbers) and data (text values,
  integer lists, dictionaries, `input()` with `int()` conversion).
  Tested 139/139 on Linux x86-64 native, Linux ARM64 qemu, and
  Windows x86-64 Wine; macOS and Windows ARM64 structural only.
- 0.4.0, 28 December 2026: the next increments after 0.3.0.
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
