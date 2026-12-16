---
title: Home
---

# ZandP

*A Python-like programming language built from scratch — starting from
hand-written machine code*

Hi, I'm King. ZandP is a small programming language I'm building from the
bottom up. The syntax looks like Python because I like how Python reads,
but underneath there is no Python. There is no C either, and no
assembler. The first compiler was written by hand in x86-64 machine code,
byte by byte, and the whole compiler is 4,886 bytes.

ZandP is part of [Zandrix](https://github.com/ZandrixLabs), where I build
products that are more efficient, faster, and free. A compiler you can
hold in 5 KB, that turns your program into a standalone executable with
nothing to install, felt like the right place to start.

---

## Why ZandP?

- **Built from scratch** — the stage-0 compiler is hand-encoded x86-64
  machine code. No other language underneath it.
- **Tiny** — 4,886 bytes of compiler, and the programs it produces need
  no runtime and no installation.
- **Readable** — Python-style indentation, `print(...)`, `def` and
  `return`. If you can read Python, you can read ZandP.
- **Honest** — version 0.1.0 is small and says so. Integers, print,
  if/else, while, and functions with recursion work today; the limits
  are written down, not hidden.

---

## Quick install

You need Linux on x86-64. Download the `zandp` binary from the
[latest release](https://github.com/ZandrixLabs/zandp/releases), then:

```bash
chmod +x zandp-linux-x86_64
./zandp-linux-x86_64 < hello.zp > hello
chmod +x hello
./hello
```

See [Installation](installation.md) for building the compiler yourself
from its hex listing.

---

## Quick start

`hello.zp`:

```
print("Hello, world!")
```

And a program with a loop and a function:

```
def double(n):
    return n * 2

i = 1
while i <= 5:
    print(double(i))
    i = i + 1
```

That prints 2, 4, 6, 8, 10. The [Quick Start](quickstart.md) walks
through compiling and running your first programs, and the
[language reference](language-reference.md) describes everything
version 0.1.0 can do.

---

## Where it's going

0.1.0 is the stage-0 compiler: integers, print, if/else, while, and
functions. Next I want byte arrays and file reading and writing — that's
enough to rewrite the compiler in ZandP itself, so the language can
build itself. After that, text variables, `for` loops, lists, and a
proper standard library.
