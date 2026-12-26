---
title: Changelog
---

# Changelog

## 0.3.0 — 2026-12-24

Control flow and six native variants. Text, lists, dictionaries,
and input() are not in this release; they follow in 0.4.0.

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
self-hosting. 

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

Second 0.4.0 increment, also unreleased: integer lists. Literals
(`[1, 2, 3]`, `[]`, trailing comma allowed), `len(xs)`, indexing
with the same rules as text (0-based, negative from the end, out
of bounds is a runtime error), index assignment `xs[i] = v`,
`append(xs, v)` in place returning the list, and `pop(xs)`.
Assignment aliases, so two names or a function parameter can share
one list and see each other's changes. Empty lists are false in a
condition. Elements are integers only for now; `print(xs)`,
`xs + ys`, and `xs == ys` are runtime type errors, and a list
compared with an integer or text is never equal. Underneath a
list is tag 2 in the tag-and-word pair, a 24-byte arena header
(length, capacity, array pointer) over a separate element array
that doubles when it fills; updating the header in place is what
makes aliasing work across growth. Core compiler is 10,096 bytes.
Test suite is 94 programs (48 language, 33 compile-error, 13
runtime-error): 94/94 on Linux x86-64 native and 94/94 on Linux
ARM64 under qemu-aarch64. Running the ARM64 variant again found
bugs the text increment had left unverified — generated code
started misaligned because the runtime messages weren't padded to
a 4-byte boundary, the arena allocator's align shift was encoded
as a bitfield extract instead of a shift, printing text took the
newline address from the zero register instead of the stack, and
the ARM64 division-by-zero message address was stale. All fixed
here. Wine could not start in this environment (its 32-bit half
is missing), so Windows x86-64 wasn't run for this increment;
macOS and Windows ARM64 build and are structurally checked only.
Dicts and `input()` are what's left of 0.4.0.

Third 0.4.0 increment, also unreleased: dictionaries. A literal is
`{"b": 2, "a": 1}` (empty `{}`, trailing comma allowed), keys are
text compared by content, and values can be any value — integer,
text, list, or another dictionary. `d[key]` reads, `d[key] = v`
writes through a named variable, `len(d)` counts entries, and
`has(d, key)` returns 1 or 0. Reading a key that isn't there stops
the program with `zandp: runtime error: missing key`. Entries keep
insertion order — overwriting a key keeps its original position —
and `for k in d:` walks the keys in that order. The loop takes a
snapshot of the keys when it starts, so adding keys inside the body
doesn't change which keys get visited, though reading `d[k]` inside
sees current values. Assignment aliases, like lists, and `==` on
dictionaries (and now lists too) compares identity: two names for
the same object are equal, two separate dictionaries with the same
entries are not. Ordering dictionaries or lists, `print(d)`, and
`d + d` are runtime type errors, and `for` over anything that isn't
a dictionary or `range(...)` is a runtime type error too — list
iteration still isn't there. Underneath a dictionary is tag 3, the
same 24-byte header shape as a list (length, capacity, entry-array
pointer) over 32-byte entries (key pointer, value tag, value word,
reserved). Lookup is a linear scan; the entry array doubles when it
fills, starting at capacity 4, and the header updates in place so
aliases survive growth.

Three bugs fell out of testing dictionaries. Printing text inside a
`for` loop crashed: the loop condition template produced an integer
result but left the previous value's tag in the tag register, so
the truthiness test dereferenced the condition as text. The ARM64
template that pops the container pair after an index assignment
popped 24 bytes instead of 16, quietly shifting the stack — index
assignment inside a loop then corrupted the loop slots. And the
Windows PE header's `SizeOfImage` didn't cover the section's
`VirtualSize`, which Wine rejects as a bad executable format; that
one was already on the development branch before dictionaries.
All three are fixed, with regression tests.

Fourth 0.4.0 increment, also unreleased: `input()` and `int()`.
`input()` takes no arguments — there is no prompt argument, print
one yourself first if you want one — and reads one line from stdin,
returning it as text without the newline. A CR before the newline
(CRLF) is stripped as well. At end of input it returns empty text
rather than stopping the program, and a last line with no newline
comes back as-is, so `int(input())` at EOF is where the error
surfaces. Reading is a byte at a time, which is slow and deliberate:
nothing past the newline is ever consumed, so consecutive calls get
consecutive lines. The line buffer starts at 64 bytes and doubles
in the arena when it fills, so long lines work. `int(x)` converts
an integer to itself and parses text strictly: optional spaces or
tabs around it, an optional `+` or `-`, then digits and nothing
else. Empty text, a bare sign, junk after the digits, and values
outside the signed 64-bit range all stop the program with
`zandp: runtime error: invalid integer` and exit code 1; a list or
a dictionary is the usual type error. The test harness learned to
feed a program stdin from a matching `.stdin` file (otherwise
`/dev/null`).

Core compiler is 11,924 bytes. Test suite is 139 programs (63
language, 42 compile-error, 34 runtime-error): 139/139 on Linux
x86-64 native, 139/139 on Linux ARM64 under qemu-aarch64, and
139/139 on Windows x86-64 under Wine, compiler and generated
programs in each case. macOS x86-64, macOS ARM64, and Windows
ARM64 build and are structurally checked only — not run. That is
the fourth of the 0.4.0 increments on the roadmap.


Fifth 0.4.0 increment, also unreleased: `chr()`, `str()`, and
`substr()`. `chr(n)` turns an integer from 0 to 255 into one-byte
text, the inverse of `ord()`; outside that range is a runtime
index error. `str(x)` turns an integer into its decimal text and
leaves text as itself, the inverse of `int()`; a list or
dictionary is a type error. `substr(s, start, count)` slices text,
clamping start and count to the text rather than erroring, so a
start past the end gives empty text. These are the pieces a
compiler written in ZandP needs to take source text apart and put
messages together.

Core compiler is 12,645 bytes. Test suite is 153 programs (64
language, 48 compile-error, 41 runtime-error): 153/153 on Linux
x86-64 native. The other five variants build; ARM64 and Windows
were not run for this increment in the environment where it was
written (no qemu or Wine there), so they are structural checks
only until the next full variant run. That closes the 0.4.0
increments; files are 0.5.0.

First 0.5.0 increment, also unreleased: `exit(code)`. It ends the
program right there with the given code, 0 to 255, and never
returns, so it works as a statement or inside an expression.
Anything that isn't an integer is the usual type error; a code
outside 0-255 stops the program with
`zandp: runtime error: exit code out of range`. Both errors exit
with code 1, and the wrong number of arguments is a compile
error, like the other builtins. Output printed before the call is
already out — print writes straight to stdout, there is no buffer
to flush. The test harness learned an optional `.expected_exit`
file for language programs that end with a non-zero code on
purpose.

Core compiler is 12,817 bytes. Test suite is 160 programs (66
language, 50 compile-error, 44 runtime-error): 160/160 on Linux
x86-64 native. The other five variants build; ARM64 and Windows
were not run for this increment in the environment where it was
written (no qemu or Wine there), so they are structural checks
only until the next full variant run. The rest of 0.5.0 — file
reading and writing, `file_exists`, `args` — is still to come.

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
