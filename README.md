# ZandP

ZandP is a small programming language I'm building from scratch. The
syntax looks like Python because I like how Python reads, but there is no
Python underneath it. There is no C either, and no assembler. The first
compiler was written by hand in x86-64 machine code, byte by byte. This
is version 0.1.0, so it's small — but it works, and it's mine from the
bottom up.

The compiler reads ZandP source on standard input and writes a Linux
x86-64 executable on standard output. The plan from here is to give the
language file reading and writing, then rewrite the compiler in ZandP
itself so the language can build itself. That's the part I'm most
looking forward to.

## Trying it

You need Linux on x86-64. Download the `zandp` binary from the latest
release, then:

```
./zandp < hello.zp > hello
chmod +x hello
./hello
```

where `hello.zp` is just:

```
print("Hello, world!")
```

There's nothing to install and no runtime. What comes out is a standalone
executable.

If you'd rather build the compiler yourself, you can. The binary attached
to the release is 4,886 bytes of hand-written machine code, and its source
is the listing in `src/stage0-listing.txt`. `src/stage0.hex` has the same
bytes as plain hex, so rebuilding is only a hex-to-binary transcription:

```
perl -ne 's/[^0-9a-fA-F]//g; print pack("H*", $_)' src/stage0.hex > zandp
chmod +x zandp
```

I wrote up how the compiler works in `docs/stage0-internals.md`,
including exactly what mechanical help I used to resolve label offsets in
the listing. I'd rather be straight about that than pretend every offset
was counted by hand.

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

There are a few more programs in `examples/`, and the tests are in
`tests/` (run them with `tests/run_tests.sh` — 31 tests, all passing at
release). The full documentation lives at
https://ZandrixLabs.github.io/zandp/ — same MkDocs setup as llmforge —
with the source in `docs/`.

## What works today

You can print text (with `\n`, `\t`, `\\`, `\"` escapes) and print integer
expressions. Variables are created by assignment and hold signed 64-bit
integers. Arithmetic is `+ - * / %` with the usual precedence,
parentheses, and unary minus, and comparisons `== != < > <= >=` give back
1 or 0. `if`/`else` and `while` work with 4-space indentation, `#` starts
a comment, and functions defined with `def` can take parameters, return
values, call each other, and call themselves — recursion works.

## What doesn't work yet

I want to be honest about this part, because it's a first version:

- Linux x86-64 only.
- Integers only. No floats, lists, dicts, classes, imports, `for` loops,
  `elif`, `and`/`or`/`not`, or string variables. Text can be printed but
  not stored in a variable yet.
- `/` truncates toward zero and `%` keeps the sign of the number on the
  left, so `-7 / 2` is `-3` and `-7 % 2` is `-1`. Dividing by zero stops
  the program with exit code 1 and an error message.
- Functions have to be defined before they're used, and only at the top
  level.
- Reading a variable that was never assigned gives 0 instead of an error.
  Inside a function, locals must be assigned before they're read.
- Limits: 15 parameters and 15 locals per function, 64 functions, 256
  global variables, names up to 15 characters, and generated programs
  under 61,440 bytes.

## Where it's going

0.1.0 is this release: integers, print, if/else, while, and functions,
compiled by the hand-written stage-0 compiler. Next I want byte arrays
and file read/write, which is enough to write the compiler in ZandP
itself. After that, text variables, `for` loops, lists, and a proper
standard library.

## License

ZandP is released under the ZandP License — see the `LICENSE` file. I
modeled the terms on the Python Software Foundation License Version 2 and
adapted them for ZandP and ZandrixAI. ZandP isn't affiliated with or
endorsed by the Python Software Foundation.

Copyright (c) 2026 ZandrixAI.
