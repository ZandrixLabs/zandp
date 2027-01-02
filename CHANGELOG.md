# Changelog

## Unreleased

Four more builtins, unreleased, for list and dictionary
completeness: `sort(xs)` sorts an integer list in place,
ascending, and returns it. `contains(container, value)` is 1
or 0 for an integer list, a text list (compared by content),
or a dictionary (like `has`). `keys(d)` returns the keys as a
text list in insertion order. `values(d)` returns the values
in the same order; because lists hold one kind, every value
must be an integer or every value text, and mixed or other
value kinds are a runtime type error. An empty dictionary
gives an empty integer list. Stage-1 knows the four names too,
with regenerated runtime offsets. Tests: Linux x86-64
suite 217/217, stage-1 tests 20/20 including bootstrap
byte-identical, tool tests 6/6, and the variant suite in
full on Linux x86-64, Linux ARM64 under qemu-aarch64, and
Windows x86-64 under Wine (77/77 language, 69/69
compile-error, 66/66 runtime-error, 5/5 command-line each).
macOS x86-64, macOS ARM64, and Windows ARM64 rebuild and
were checked structurally only, not run here.

Stage-1 self-hosting works on Linux x86-64, unreleased.
`src/stage1/stage1.zp` is the whole compiler in ZandP now:
lexer, parser, and code generation for the full language
(expressions, variables, control flow, functions, lists,
dictionaries, text, file input/output, and every builtin).
With one argument it prints the parse tree as before; with
a second it emits a Linux x86-64 ELF. It reuses the stage-0
runtime by copying it out of its own executable, so the
runtime routine offsets in the source have to be regenerated
whenever the stage-0 runtime changes; that is written down
in the file. Compiled by stage-0 it is 102,395 bytes. It
compiles itself in about 2.5 seconds, and the result
compiles the same source again to a byte-identical binary
(107,572 bytes), which is the bootstrap check in
`tests/test_stage1.py`. Equivalence against the corpus:
all 77 language programs and all 66 runtime-error programs
compiled by stage-1 behave as their expected files say.
Stage-1 code generation is Linux x86-64 only; the other
five variants are stage-0 only, and nothing here changes
that yet.

Making room for that took a memory-map change on Linux
x86-64. Generated programs there may now be up to 258,048
bytes (0x3f000), globals moved from 0x410000 to 0x440000,
and the heap arena grew from 16 MiB to 256 MiB of virtual
address space (pages are touched only as allocation reaches
them; there is still no garbage collector). The stage-1
compiler needs both: it is a 100 KB program that allocates
a text object for every character scan and frees nothing.
The other five variants keep the old map, the 61,440-byte
program limit, and the 16 MiB heap, through transforms in
`tools/make_variants.py`.

Running the variants under qemu and Wine for this increment
found two older ARM64 bugs, both fixed here. Generated
ARM64 programs have crashed since the self-hosting builtins
landed: the runtime length stopped being a multiple of 4,
so the entry point landed mid-instruction. The compiler now
aligns the entry point after copying the runtime. And
`args()` on Linux ARM64 captured argc/argv from registers
Linux does not set; it reads them off the stack now, which
is where Linux puts them.

Tests for this increment: Linux x86-64 suite 203/203,
stage-1 tests 20/20 (including the corpus equivalence and
bootstrap checks above), and the variant suite in full on
every variant this environment can run: Linux x86-64,
Linux ARM64 under qemu-aarch64, and Windows x86-64 under
Wine each pass 77/77 language, 69/69 compile-error, 66/66
runtime-error, and 5/5 command-line checks. The macOS
variants and Windows ARM64 rebuild and were checked
structurally only; nobody has run them here. All six
variants rebuild at 17,860 to 33,473 bytes; the core
compiler is 17,727 bytes.

The compiler itself takes two flags now, on the development
branch: `zandp --help` (or `-h`) prints usage and `zandp
--version` (or `-V`) prints the version, both to standard output
with exit code 0. With no arguments it compiles standard input
to standard output as before. Any other argument is a usage
error on standard error with exit code 2 and nothing on standard
output. The version string in a development build says so
(`zandp 0.5.0-dev`); a release build will carry its release
number. The flags are implemented in every variant's host shim.
Linux x86-64 is run and tested here; the other five variants
rebuild and were checked structurally, not run, in this
environment (no qemu or Wine), so their flag handling is
unverified until somebody runs them.

Eight builtins join them, also unreleased: `abs`, `min`, and
`max` on integers, and `upper`, `lower`, `strip`, `split`, and
`replace` on text. `split` returns a text list of the kind
`args()` returns. An empty separator is the runtime error
`zandp: runtime error: empty separator`, exit 1. Tests: Linux
x86-64 suite 203/203 (198 corpus programs, including 16 new
ones, plus 5 command-line checks), tool tests 6/6, stage-1
tests 16/16, all six variants rebuild (17,068 to 32,397 bytes;
core compiler 16,907 bytes).

The four builtins cut from 0.5.0 are on the development branch
now, as the first work of self-hosting. They are not in a release
yet; 0.5.0 below is still the latest release.

`read_file(path)` returns the whole file as text, byte for byte,
NUL bytes included. A missing or unreadable file, a directory
included, stops the program with
`zandp: runtime error: cannot read file` and exit code 1.
`write_file(path, text)` creates the file or truncates it,
writes the text, and returns the number of bytes written; a
failure is `zandp: runtime error: cannot write file`, exit 1.
`write_bytes(path, list)` writes an integer list as raw bytes.
Every element is checked to be 0-255 before the file is opened,
so a bad element (`zandp: runtime error: byte out of range`,
exit 1) leaves an existing file untouched. That is the builtin
the stage-1 compiler will emit executables with.

`args()` returns the command-line arguments, program name
excluded, as a list of text. Integer lists only hold integers,
so this is a separate kind of list: `len`, indexing (negative
from the end), and `pop` work and give back text; `append` and
index assignment are type errors, and printing the list itself
is a type error too. Each call builds a fresh list. On Windows
the command line is split on spaces and tabs, and a token that
starts with a double quote runs to the closing quote, quotes
not included; backslashes are ordinary characters. That is
simpler than the full Windows quoting rules, and it is what we
document rather than pretend otherwise.

Paths are handed to the operating system as C strings, same as
`file_exists`, so a NUL byte in the text ends the path there.
New files are created mode 0644 where the system has modes.

Tests: Linux x86-64 suite 182/182 (71 language, 59
compile-error, 52 runtime), tool tests 6/6, all six variants
rebuild with the right format (14,431 to 28,989 bytes; core
compiler 14,270 bytes). Linux ARM64 and Windows x86-64 were not
run for this increment (no qemu/Wine in this environment);
macOS x86-64, macOS ARM64, and Windows ARM64 are structural
only, runtime unverified. The new ARM64 and Windows/macOS x86-64
runtime code was checked by disassembling it and comparing
against the listing comments, which also caught a wrong
add-immediate encoding in the macOS ARM64 allocator that
predates this work; that is fixed here, but it has still never
run on a Mac.

First stage-1 slice is in too: `src/stage1/lexer.zp`, a lexer
written in ZandP using `args()` and `read_file`, compiled by
stage-0. It prints NAME, INT, TEXT, and SYM tokens, one per
line, plus NEWLINE, INDENT, and DEDENT from an indent stack:
blank and comment-only lines emit none of those, brackets
suppress them across continuation lines, closing DEDENTs are
emitted at end of file, and a dedent to a level that was never
indented to exits 1 instead of guessing. Augmented assignment
(`+= -= *= /= %=`) is one SYM token. Checked over the whole
191-file corpus (182 tests, 8 examples, the lexer itself):
191/191 exit 0. This is a lexer, not a compiler yet.

Second stage-1 slice: `src/stage1/parser.zp`, a recursive-descent
parser written in ZandP, compiled by stage-0. It reads a lexer
token dump and prints an S-expression tree; it stores no AST
yet. It covers `def`, `if`/`else if`/`else`, `while`, `for`,
`break`/`continue`, `return`, assignment and augmented assignment
(including index targets like `xs[0] = 9` and `d["k"] += 1`),
and expression statements, with `or`/`and`/`not`, one comparison,
`+ -`, `* / %`, unary `-`, calls, indexing, list and dict
literals (trailing comma included, as stage-0 accepts), and
INT/TEXT/NAME atoms. One self-recursive `parse(mode)` function
does the work, because stage-0 requires functions to be defined
before use and mutually recursive rule functions do not compile.
Errors name the token index, kind, and text. Whether
`break`/`continue` sit inside a loop is not checked at this
stage. Over the 191-file corpus the
parser now accepts 173 files (up from 123 in the first slice);
the 18 it rejects are all compile-error test files, which
should fail loud. Parser tests 13/13 and the stage-0 suite
182/182 on Linux x86-64; other variants were not run for this
increment, and macOS/Windows ARM64 stay structural only,
runtime unverified.

Third stage-1 slice: the lexer now tracks line numbers. Each
token dump line starts with the 1-based source line the token
starts on (`3 NAME x`, `5 DEDENT`), blank and comment lines
still advance the counter, bracket-continuation lines tag
their own tokens, and the NEWLINE/DEDENTs emitted at end of
file carry the last token's line. A literal newline inside
TEXT prints as `\n` so one token stays on one dump line. The
parser reads the line and its errors name it first, for
example `parser: expected atom at line 4, token 6 (SYM +)`;
dumps without a line still parse and report the line as
unknown. The lexer's own inconsistent-dedent error names its
line too. Line state lives in a dict, not locals: the lexer's
`main()` was already at stage-0's local-variable limit, and
one more local fails to compile. Lexer tests 10/10 and parser
tests 16/16 on Linux x86-64. Over the corpus, now 192 files
with `parser.zp` itself included, the lexer exits 0 on
192/192 and the parser accepts 175; on the previous 191-file
set it accepts 174, the same files the previous lexer/parser
pair accepted, so nothing regressed. The 17 files it rejects
are compile-error test files. Other variants were not run for
this increment; macOS and Windows ARM64 stay structural only,
runtime unverified.

Fourth stage-1 slice: lexer and parser are one file now,
`src/stage1/stage1.zp`. The lexer fills the parser's token
tables directly instead of printing a dump for the parser to
read back, so the front end takes a `.zp` source file and
prints the parse tree in one run. Grammar, token lines, and
error messages are unchanged: over the 193-file corpus that
existed before the merge (the old pair and the merged file
included), the single file's output and exit code matched the
lexer-then-parser pipeline on 193/193 files. Compiled by
stage-0 it is 39,466 bytes, under the 61,440-byte
generated-program cap, with room left for codegen. The old
`lexer.zp` and `parser.zp` are gone; their tests are one
suite, `tests/test_stage1.py`, 12/12 on Linux x86-64,
including the size cap and a corpus run (174 of 191 files
parse; the 17 rejected are compile-error files). Other
variants were not run for this increment; macOS and Windows
ARM64 stay structural only, runtime unverified.

Fifth stage-1 slice: codegen starts. The parser now stores
a flat node table (parallel dicts by node id) and prints
the same S-expression tree from it, so tree output is
unchanged. With a second argument, `stage1 in.zp out`,
it emits a Linux x86-64 ELF for a narrow subset: top-level
`print(text)`, `print(int)`, and `exit(int)`, in order,
with a plain exit 0 appended. Anything else fails loud
naming the source line, before the output file is touched,
so an existing output survives a failed compile. The
emitted file is created mode 0644; `chmod +x` it to run.
Compiled by stage-0 the front end is 55,490 bytes, still
under the 61,440-byte cap. Tests: `tests/test_stage1.py`
16/16 on Linux x86-64, including running the emitted ELF;
stage-0 suite unchanged. Other variants were not run for
this increment; macOS and Windows ARM64 stay structural
only, runtime unverified.

## 0.5.0 — 2026-12-29

0.5.0 is the latest release. We pulled it forward from 30 Dec, and
that meant cutting scope rather than moving the date or skipping
tests: `exit(code)` and `file_exists(path)` ship; `read_file`,
`write_file`, `write_bytes`, and `args` do not. They are next, as
the first work of self-hosting.

`exit(code)` ends the program with the given code and never
returns. One integer argument from 0 to 255; wrong arity is a
compile error, anything else is a runtime error and the program
exits 1. `file_exists(path)` returns 1 when the path exists and 0
when it does not.

Tests: Linux x86-64 suite 164/164 (67 language, 52 compile-error,
45 runtime), tool tests 6/6, all six variants rebuild with the
right format. Linux ARM64 and Windows x86-64 were not re-run for
this release (no qemu/Wine in the release environment); macOS
x86-64, macOS ARM64, and Windows ARM64 are structural only,
runtime unverified.

## 0.4.0 — 2026-12-28

0.4.0 was: the five increments below — text
values, integer lists, dictionaries, `input()`/`int()`, and
`chr()`/`str()`/`substr()`. Next is 0.5.0 (unreleased): files.

First 0.4.0 increment: text values. A text literal
is now an expression — store it, pass it, return it, `print(s)`.
`len(s)`, `s + t` concatenation, `s[i]` indexing (0-based, negative
from the end, out of bounds is a runtime error), `ord(s)`, and
content comparisons. Values became a tag-and-word pair (tag 0 int,
1 text) with a 16 MiB bump arena in generated programs. Core
compiler 9,090 bytes, 75 tests, 75/75 on Linux x86-64 native; the
other variants built but weren't run for that increment.

Second 0.4.0 increment: integer lists. Literals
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

Third 0.4.0 increment: dictionaries. A literal is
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

Fourth 0.4.0 increment: `input()` and `int()`.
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


Fifth 0.4.0 increment: `chr()`, `str()`, and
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
language, 48 compile-error, 41 runtime-error). zandp-macos-arm64 is included but unverified: it has not run on macOS ARM64 hardware or CI (the macos-14 runner was retired before it started). zandp-macos-x86_64 and zandp-windows-arm64.exe are structural checks only, not run. Linux x86-64, Linux ARM64 and Windows x86-64 passed 153/153.
That closes the 0.4.0 increments; files followed in 0.5.0.

## 0.3.0 — 2026-12-23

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
native variants in 0.3.0 above.)

## 0.1.0

First release. Stage-0 compiler, hand-written x86-64 machine code,
compiling ZandP (integers, print, if/else, while, functions with
recursion) to standalone Linux x86-64 executables. Language
reference, examples, and tests included.
