---
title: Quick Start
---

# Quick Start

A ZandP program is a text file ending in `.zp`. The compiler reads it
on standard input and writes a standalone executable on standard
output. Which OS that executable is for depends on the variant you
picked (`zandp-<host>-to-<target>`); examples here use Linux x86-64.
[Installation](installation.md) covers the other systems and how far
each is verified.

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

Assignment creates a variable, like Python. Blocks are 4-space
indentation, header lines end with `:`. No braces, no semicolons.

```
# Count from 1 to 5
i = 1
while i <= 5:
    print(i)
    i = i + 1
```

`#` starts a comment. `if`/`else` is what you'd expect:

```
i = 4
if i % 2 == 0:
    print("even")
else:
    print("odd")
```

## Functions

`def` defines a function, `return` gives back a value, and functions
can call themselves:

```
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

print(factorial(10))
```

Prints `3628800`. Define functions before you use them, top level
only — the compiler won't look ahead.

From here: [Writing ZandP](guides/writing-zandp.md) for a tour,
[Examples](guides/examples.md) for complete programs, and the
[language reference](language-reference.md) for everything 0.2.0 does,
limits included.
