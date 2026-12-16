# ZandP

ZandP is a small programming language with Python-like syntax, built from
scratch. Version 0.1.0.

The first compiler (stage-0) was hand-written in x86-64 machine code — no C,
no Python, no assembler. It reads ZandP source on standard input and writes a
Linux x86-64 executable on standard output. The plan is to rewrite the
compiler in ZandP itself once the language can read and write files, so the
language becomes self-hosting.

## Quick start

You need Linux on x86-64. The compiler is a single executable called `zandp`:

```
./zandp < hello.zp > hello
chmod +x hello
./hello
```

where `hello.zp` is:

```
print("Hello, world!")
```

That prints `Hello, world!`.

There is nothing to install and no runtime to link against. The compiler
turns your program into a standalone executable.

The `zandp` binary attached to each release is the stage-0 compiler itself:
4,886 bytes of hand-written x86-64 machine code. Its source is the hex
listing in `src/stage0-listing.txt`; `src/stage0.hex` is the same bytes as
plain hex, and rebuilding the binary is just a hex-to-binary transcription:

```
perl -ne 's/[^0-9a-fA-F]//g; print pack("H*", $_)' src/stage0.hex > zandp
chmod +x zandp
```

How it works, including exactly what mechanical help was used to resolve
label offsets in the hand-encoded listing, is documented in
`docs/stage0-internals.md`.

## Example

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

More examples are in `examples/`. The full language reference for this
version is in `docs/language-reference.md`, and the test programs are in
`tests/` (run them with `tests/run_tests.sh`).

## What works in 0.1.0

- `print("text")` with the escapes `\n`, `\t`, `\\`, and `\"`
- `print(...)` of an integer expression
- Variables created by assignment, holding signed 64-bit integers
- Arithmetic `+ - * / %` with the usual precedence, parentheses, and
  unary minus
- Comparisons `== != < > <= >=`, producing 1 or 0
- `if` / `else` and `while`, with blocks defined by 4-space indentation
- `#` comments
- Functions defined with `def`, parameters, `return`, recursion, and calls
  both inside expressions and as statements on their own

## Limitations

This is a first version, and it is honest about being one:

- Linux x86-64 only.
- Integers only: signed 64-bit. There are no floats, lists, dicts, classes,
  imports, `for` loops, `elif`, `and` / `or` / `not`, or string variables.
  Text literals can be printed, but not stored.
- `/` truncates toward zero and `%` is a remainder with the sign of the
  dividend, so `-7 / 2` is `-3` and `-7 % 2` is `-1`. Dividing or taking a
  remainder by zero ends the program with exit code 1 and an error message.
- Functions must be defined before they are used, and only at the top level.
- Reading a variable that was never assigned gives 0 instead of an error.
  Inside a function, local variables must be assigned before they are read.
- At most 15 parameters and 15 local variables per function, 64 functions,
  and 256 global variables. Names are at most 15 characters long.
- Generated programs are limited to under 61,440 bytes.

## Roadmap

- 0.1.0 (this release): integers, `print`, `if`/`else`, `while`, and
  functions, compiled by the hand-written stage-0 compiler.
- Next: byte arrays and file read/write, which is enough to write the
  compiler in ZandP itself and self-host.
- Later: text variables, `for` loops, lists, and a richer standard library.

## License

ZandP is released under the ZandP License (see `LICENSE`). The license text
is modeled on the terms of the Python Software Foundation License Version 2,
adapted for ZandP and ZandrixAI. ZandP is not affiliated with or endorsed by
the Python Software Foundation.

Copyright (c) 2026 ZandrixAI.
