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
is 5,625 bytes. All 15 variants regenerated. Test suite is 44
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

Core compiler is 7,793 bytes, still hand-encoded; the 15 variants
are 7,952 to 11,206 bytes. Test suite is 67 programs (38 language,
29 error): 67/67 compile/error on all five targets, 38/38 programs
run on Linux x86-64 native, Linux ARM64 under qemu-aarch64, and
Windows under Wine. macOS targets are compile-checked only, as
before — still not run on a Mac. 0.3.0 is not released yet; this
merges at the monthly release.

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
Android or iOS. Original `./zandp` untouched at 4,886 bytes.

## 0.1.0

First release. Stage-0 compiler, hand-written x86-64 machine code,
compiling ZandP (integers, print, if/else, while, functions with
recursion) to standalone Linux x86-64 executables. Language
reference, examples, and tests included.
