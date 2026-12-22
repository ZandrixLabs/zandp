# ZandP

A small programming language with Python-like syntax, built from scratch.
No Python underneath. No C, no assembler either — the first compiler was
written by hand in x86-64 machine code, byte by byte, and it's 4,886
bytes. We're at 0.2.0 now. Still small. It works, though.

The compiler reads source on standard input and writes a standalone
executable on standard output. 0.2.0 took it to Windows and macOS.
On the development branch there are six native variants — Linux,
Windows, and macOS, each on x86-64 and ARM64 — named
`zandp-<os>-<arch>`. Each one runs on that system and builds programs
for that same system. The table further down says what we've actually
run and what we haven't, because that part matters.

After this, the plan is file reading and writing in the language, then
rewriting the compiler in ZandP itself. Self-hosting. That's the whole
point of stage-0 existing.

## Trying it

On Linux x86-64, grab the `zandp` binary from the latest release:

```
./zandp < hello.zp > hello
chmod +x hello
./hello
```

where `hello.zp` is just:

```
print("Hello, world!")
```

Nothing to install, no runtime. What comes out runs on its own.

You can also rebuild the compiler yourself, and honestly we'd rather you
did than trust a binary. The source is the listing in
`src/core/stage0-listing.txt`; `src/core/stage0.hex` is the same bytes as plain
hex, so rebuilding is a hex-to-binary transcription:

```
perl -ne 's/[^0-9a-fA-F]//g; print pack("H*", $_)' src/core/stage0.hex > zandp
chmod +x zandp
```

How it works — including exactly what mechanical help was used to resolve
label offsets in the listing — is in `docs/stage0-internals.md`. We'd
rather spell that out than pretend every offset was counted by hand.

## What a program looks like

```
# Count and classify numbers
limit = 10
i = 1

while i <= limit:
    if i % 2 == 0:
        print(i)
        print("is even")
    else:
        print(i)
        print("is odd")
    i = i + 1

def double(n):
    return n * 2

print(double(21))
```

More programs in `examples/`. Tests in `tests/` — `tests/run_tests.sh`,
94 of them, all passing on the development branch. Full docs at
https://ZandrixLabs.github.io/zandp/ (same MkDocs setup as llmforge),
source in `docs/`.

## What works today

Print text (escapes `\n`, `\t`, `\\`, `\"`) and print integer
expressions. Variables are created by assignment and hold signed 64-bit
integers. Arithmetic is `+ - * / %` with the usual precedence,
parentheses, unary minus. Comparisons `== != < > <= >=` give back 1 or
0. `if`/`else` and `while` use 4-space indentation, `#` starts a
comment, and `def` functions take parameters, return values, call each
other, and call themselves. Recursion works — tested to depth 500.

## What doesn't work yet

Plenty. It's an early language and the limits are real:

- Six native variants on the development branch: Linux, Windows, and
  macOS on x86-64 and ARM64, including Windows ARM64. No Android, no
  iOS, and no 32-bit. Cross-compiling to another system from one
  machine isn't offered; that comes back as a `--target` flag after
  self-hosting.
- No floats, dicts, classes, imports, or `elif` yet. Text variables
  and integer lists are on the development branch (0.4.0 increments,
  unreleased): store text, `len()`, `+` to concatenate, `s[i]`
  indexing, `ord()`, text comparisons, list literals, `append()`,
  `pop()`, and `xs[i] = v`. `input()` (one line from stdin, no
  prompt argument, empty text at EOF) and `int()` conversion are
  in too. Dicts come next in 0.4.0.
  (0.3.0 control flow is done on the development branch: `else if`
  chains, `and`/`or`/`not` with short-circuit evaluation,
  `True`/`False`, `break`/`continue`, `for` over `range`, augmented
  assignment, and line numbers in compile errors. It ships with the
  next monthly release, not in 0.2.0.)
- `/` truncates toward zero, `%` keeps the sign of the left side, so
  `-7 / 2` is `-3` and `-7 % 2` is `-1`. Dividing by zero stops the
  program with exit code 1 and an error message.
- Functions must be defined before they're used, top level only.
- Reading a variable that was never assigned gives 0, not an error.
  Inside a function, locals must be assigned before they're read.
- Limits: 15 parameters and 15 locals per function, 64 functions, 256
  global variables, names up to 15 characters, generated programs under
  61,440 bytes.

## Where it's going

0.1.0 was the stage-0 compiler on Linux: integers, print, if/else,
while, functions. 0.2.0 took that same language to more operating
systems without changing the syntax. 0.3.0 control flow is done on the development branch (see above),
and so are the first 0.4.0 increments: text values, integer
lists, and `input()` with `int()` conversion. Next up is
dictionaries, then file read/write —
enough to write the compiler in ZandP itself and self-host.

## Operating systems

Six native variants, named `zandp-<os>-<arch>` (`.exe` on Windows):
`zandp-linux-x86_64`, `zandp-windows-x86_64.exe`,
`zandp-macos-x86_64`, `zandp-linux-arm64`, `zandp-windows-arm64.exe`,
`zandp-macos-arm64`. Pick the one matching your computer. Each runs
there and builds programs for that same system. On the development
branch they are 10,993 to 23,638 bytes. Same language everywhere; only
the executable format and generated runtime change (ELF, PE with a
kernel32 import table, or Mach-O). 0.2.0 is still the latest release;
the six-variant layout ships with the next monthly release.

What we've actually run on the development branch for the
`input()`/`int()` increment (115 tests: 56 language, 37
compile-error, 22 runtime-error): Linux x86-64 115/115 native,
Linux ARM64 115/115 under qemu-aarch64, and Windows x86-64 113/115
under Wine 9.0, compiler and generated programs both. The two
Windows failures (`for_range`, `for_in_function`) crash printing
inside a `for` loop and reproduce on the unmodified development
branch, so they predate this increment. The Wine run
needed a PE header fix first — `SizeOfImage` did not cover the
section `VirtualSize`, so Wine rejected the Windows compiler as a
bad executable format; that was already broken before this
increment. macOS and Windows ARM64 are structural checks only, as
before. The integer-lists increment before it ran 94/94 native and
94/94 under qemu-aarch64, and getting ARM64 running again for that
one turned up bugs the text increment had left unverified, all
fixed there.
Earlier 0.3.0 verification (67 tests) was:

| Variant | Verified |
| --- | --- |
| Linux x86-64 | 38/38 compile+run native, 29/29 error |
| Linux ARM64 | 38/38 compile+run under qemu-aarch64, 29/29 error |
| Windows x86-64 | 38/38 compile+run under Wine 9.0, 29/29 error |
| Windows ARM64 | 38/38 compile+run and 29/29 error through a qemu PE harness with kernel32 stubs — not real Windows |
| macOS x86-64 / ARM64 | compile-checked and structurally inspected only |

Caveats, plainly: Wine isn't Windows, qemu isn't ARM hardware, and
the Windows ARM64 harness stubs kernel32 with Linux syscalls, so
those rows still want a run on the real thing. The macOS variants
haven't run on a Mac at all yet — we checked Mach-O structure and
disassembly, nothing more. macOS ARM64 programs also need an ad-hoc
signature before they'll start (`codesign --force --sign - ./program`),
because unsigned ARM64 code gets killed on Apple Silicon. We'd rather
say that here than claim support we haven't seen work.

## License

ZandP is released under the ZandP License — see `LICENSE`. The terms are
modeled on the Python Software Foundation License Version 2, adapted for
ZandP and Zandrix. ZandP isn't affiliated with or endorsed by the
Python Software Foundation.

Copyright (c) 2026 Zandrix.
