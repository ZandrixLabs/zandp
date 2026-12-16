---
title: Quick Start
---

# Quick Start

A ZandP program is a text file ending in `.zp`. The compiler reads it on
standard input and writes a Linux executable on standard output:

```bash
./zandp < program.zp > program
chmod +x program
./program
```

## Your first program

```
print("Hello, world!")
```

`print` takes text in double quotes, or an integer expression:

```
print(6 * 7)
```

That prints `42`.

## Variables and loops

Variables are created by assignment, like Python. Blocks are defined by
4-space indentation and end with a `:` on the header line — no braces,
no semicolons.

```
# Count from 1 to 5
i = 1
while i <= 5:
    print(i)
    i = i + 1
```

`#` starts a comment. `if` and `else` work the way you'd expect:

```
i = 4
if i % 2 == 0:
    print("even")
else:
    print("odd")
```

## Functions

Functions are defined with `def`, return values with `return`, and can
call themselves:

```
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

print(factorial(10))
```

That prints `3628800`. Functions must be defined before they're used,
and only at the top level of the program.

## Where to go next

- [Writing ZandP](guides/writing-zandp.md) — a tour of the language
- [Examples](guides/examples.md) — complete programs to read and run
- [Language reference](language-reference.md) — everything 0.1.0 does,
  including its limits
