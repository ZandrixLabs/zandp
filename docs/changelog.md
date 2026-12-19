---
title: Changelog
---

# Changelog

## Unreleased (0.3.0 in progress)

0.3.0 increments so far, on the development branch — not released
yet.

`else if` chains, spelled out instead of `elif` (writing `elif` is a
compile error), and optional parentheses around conditions:
`if (x > 0):`, `else if (x == 0):`, `while (i < 10):`. The core
compiler grew from 4,886 to 5,052 bytes, still hand-encoded.

Then `and` / `or` / `not`, with short-circuit evaluation: the right
side of `and`/`or` is skipped when the left side decides it, so
`x != 0 and 10 / x > 1` is safe at `x = 0`. Results are 1 or 0,
like comparisons. Precedence is comparisons, then `not`, then
`and`, then `or`. The three words are reserved names now; names
containing them (`android`, `nothing`) still work. Core compiler
is 5,625 bytes. Test suite is 44
programs now (33 language, 11 error).

Then the rest of 0.3.0, one increment at a time, each tested before
the next started. `True` and `False` as integer literals 1 and 0
(reserved words; `print(True)` prints `1`). `break` and `continue`
in `while` loops, innermost loop only, a compile error outside a
loop. `for i in range(...)` with one, two, or three arguments,
negative steps included; the arguments are evaluated once, a step
of 0 is an empty loop, and `break`/`continue` work inside. Augmented
assignment `+= -= *= /= %=` for globals, locals, and parameters.
And compile errors now report the source line:
`zandp: error: line 12`, still exit code 1 with nothing on stdout,
on every host including the Windows shim. The error tests assert
the exact message, line number included.

Core compiler is 7,793 bytes, still hand-encoded. Test suite is 67
programs (38 language, 29 error).

Then the variant layout changed. Instead of a host/target matrix,
there are six native variants — Linux, Windows, and macOS on x86-64
and ARM64, named `zandp-<os>-<arch>` — each running on that system
and building for that same system. Windows ARM64 is new. The ARM64
compilers run the translated core (tools/arm64_host.py, a disclosed
mechanical aid) with hand-encoded ARM64 host shims, headers,
templates, and runtimes. Sizes are 7,952 to 18,854 bytes.
Verification: 38/38 compile+run and 29/29 error on Linux x86-64
native, Linux ARM64 under qemu-aarch64, and Windows x86-64 under
Wine; Windows ARM64 38/38 and 29/29 through a qemu PE harness with
kernel32 stubs, which is not real Windows; macOS x86-64 and ARM64
compile-checked and structurally inspected only, still not run on
a Mac. Cross-compiling returns as a `--target` flag after
self-hosting. 0.3.0 is not released yet; this merges at the monthly
release.

First 0.4.0 increment, also unreleased: text values. A text literal
is now an expression, so it can be stored in a variable, passed to
and returned from functions, and printed with `print(s)`. `len(s)`
gives the byte length, `s + t` concatenates, `s[i]` gives a
one-character text (0-based, negative indexes count from the end,
out of bounds is a runtime error), and `ord(s)` gives the first
byte as a number. Comparisons work on text by content; comparing
text with an integer gives 0 for `==` and 1 for `!=`, and ordering
across types is a runtime type error. Empty text is false in a
condition. Underneath, values are now a tag-and-word pair (tag 0
int, 1 text) and generated programs get a 16 MiB bump arena for
concatenation and indexing results; there is still no garbage
collector, and running out of arena is a runtime error, not a
crash. Lists, dicts, and `input()` are the next 0.4.0 increments,
not in yet. Core compiler is 9,090 bytes. Test suite is 75 programs
(43 language, 29 compile-error, 3 runtime-error), 75/75 on Linux
x86-64 native; the other five variants build and are structurally
checked here, but qemu and Wine were not available for this
increment, so ARM64 and Windows runtime behaviour for text is not
verified yet and macOS remains unverified on real hardware.

## 0.2.0

More operating systems. Hosts: Linux, Windows, macOS on x86-64.
Targets: those three plus Linux ARM64 and macOS ARM64 — 15 variants,
`zandp-<host>-to-<target>` in `dist/`, built from the shared
hand-encoded core and per-OS fragments in `src/variants/` by
`tools/make_variants.py`. Language unchanged. Windows output is PE32+
console executables importing kernel32, macOS x86-64 is a static
Mach-O on direct BSD syscalls, and ARM64 got a new hand-encoded
backend covering the full v0 language.

Verification, plainly: Linux x86-64 31/31 native, Linux ARM64 25/25
under qemu-aarch64, Windows host and programs through the full suite
under Wine 9.0, macOS compile-checked and structurally inspected
only — not run on a Mac yet. macOS ARM64 output needs an ad-hoc
`codesign` before it'll start. No native ARM64 host compiler, no
Android or iOS. Original `./zandp` untouched at 4,886 bytes. (The
host/target variant layout in this release was replaced by the six
native variants in Unreleased above.)

## 0.1.0

First release. Stage-0 compiler, hand-written x86-64 machine code,
compiling ZandP (integers, print, if/else, while, functions with
recursion) to standalone Linux x86-64 executables. Language
reference, examples, and tests included.
