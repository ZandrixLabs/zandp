---
title: Home
---

# ZandP

Python-like syntax. Hand-written machine code underneath.

ZandP is a small language we're building from the bottom up. It reads
like Python because we like how Python reads, but there's no Python in
it, and no C or assembler either. The first compiler was encoded by
hand in x86-64 machine code. All 4,886 bytes of it.

It's part of [Zandrix](https://github.com/ZandrixLabs), where we build
products that are more efficient, faster, and free. A compiler under
5 KB that turns your program into a standalone executable — no install,
no runtime — seemed like a reasonable place to start.

What you get in 0.5.0, the latest release: exit(code), file_exists(path), plus everything from 0.4.0 — integers, text, lists,
dictionaries, `input()`/`int()`, print, if/else, while, and functions
with recursion, on Linux, Windows, and macOS — six native variants,
those three systems on x86-64 and ARM64. Next is self-hosting: the stage-1 compiler written in ZandP. The file and argument builtins it needs (`read_file`, `write_file`, `write_bytes`, `args`) are on the development branch, unreleased. The limits are written down in the
[language reference](language-reference.md), not hidden. Some of them
will annoy you. They annoy us too; they're next on the list.

## Quick install

On Linux x86-64, download the compiler from the
[latest release](https://github.com/ZandrixLabs/zandp/releases):

```bash
chmod +x zandp-linux-x86_64
./zandp-linux-x86_64 < hello.zp > hello
chmod +x hello
./hello
```

Other systems, and how far each one is actually verified, are on the
[Installation](installation.md) page. Short version: Linux is
native-tested, Windows ran under Wine, ARM64 Linux ran under qemu, and
macOS hasn't run on a Mac yet. We say so wherever it comes up.

## A first program

`hello.zp`:

```
print("Hello, world!")
```

Loops and functions look like you'd expect:

```
def double(n):
    return n * 2

i = 1
while i <= 5:
    print(double(i))
    i = i + 1
```

Prints 2, 4, 6, 8, 10. The [Quick Start](quickstart.md) goes through
compiling and running things properly.

## Where it's going

0.1.0 was stage-0 on Linux. 0.2.0 took the same language to Windows,
macOS, and ARM64. On the development branch since then: control
flow (`else if`, `and`/`or`/`not`, `for` over `range`), text
values, integer lists, dictionaries, and `input()` with `int()`
conversion. Next: file
reading/writing, which is enough to rewrite the compiler in ZandP
itself so the language builds itself.
