# ZandP language reference (0.2.0)

What the stage-0 compiler implements in 0.2.0. The language didn't
change from 0.1.0 — 0.2.0 added operating systems, not syntax. It's a
small Python-like subset, deliberately. The compiler was hand-written
in machine code, so the language grows as the compiler does.

Compiling a program:

```
./zandp < program.zp > program
chmod +x program
./program
```

Source in on stdin, standalone executable out on stdout. The format
depends on the variant: ELF for Linux (x86-64 and ARM64), PE for
Windows x86-64, Mach-O for macOS (x86-64 and ARM64). Variants are
named `zandp-<host>-to-<target>`; [Installation](installation.md)
says which exist and how far each is verified. Two practical notes:
Windows output needs an `.exe` name to run, and macOS ARM64 output
needs an ad-hoc signature (`codesign --force --sign -`) before macOS
will start it.

## Program structure

Statements, one per line. Blocks are indentation — exactly 4 spaces
per level, no tabs — and headers end with `:`. No braces, no
semicolons.

`#` comments to end of line. Blank lines are ignored.

```
# a comment
x = 5

print(x)
```

## Values

Two kinds. Signed 64-bit integers, which go in variables and
expressions. And text literals in double quotes, which for now can
only be printed — you can't store one in a variable yet.

## Variables

Variables are created by assignment:

```
x = 5
x = x + 1
print(x)
```

Reading a variable that was never assigned gives 0. Not an error —
a wart we know about. Names cap out at 15 characters.

Top-level assignments are global. Assignments inside a function are
local to it (see Functions).

## Printing

`print` takes one argument and adds a newline after it:

```
print("Hello, world!")
print(42)
print(6 * 7)
```

Inside a text literal, four escape sequences are supported:

| Escape | Meaning        |
| ------ | -------------- |
| `\n`   | newline        |
| `\t`   | tab            |
| `\\`   | backslash      |
| `\"`   | double quote   |

```
print("one\ntwo")
print("a\tb")
```

## Expressions

Operators, tightest binding first:

1. `*`, `/`, `%`
2. `+`, `-`
3. Comparisons: `==`, `!=`, `<`, `>`, `<=`, `>=`
4. `not`
5. `and`
6. `or`

Parentheses group as usual, and `-` can be used as a unary minus:

```
print(2 + 3 * 4)
print((2 + 3) * 4)
print(-5 + 3)
```

Division and remainder truncate toward zero, every target:

- `/` truncates toward zero: `7 / 2` is `3`, `-7 / 2` is `-3`.
- `%` is a remainder with the sign of the dividend: `7 % 2` is `1`,
  `-7 % 2` is `-1`.

Divide or remainder by zero and the program ends: exit code 1,
error message, no value. One edge case differs by target and we're
not papering over it: `-9223372036854775808 / -1` has no 64-bit
answer. ARM64 wraps it back to `-9223372036854775808`, remainder 0.
x86-64 traps in hardware and the program dies with a signal.

Comparisons produce 1 or 0, usable anywhere an integer is:

```
print(3 < 5)
print(3 == 5)
```

This prints `1` and then `0`.

`and`, `or`, and `not` combine values the Python way, and also
produce 1 or 0 — never one of the operands — so they work in
`print`, assignments, conditions, and `return` alike:

```
x = 7
print(x > 0 and x < 10)
print(not x == 7)
```

That prints `1` and then `0`. `not` binds looser than comparisons,
so `not x == 7` means `not (x == 7)`, and `and` binds tighter than
`or`, so `1 or 0 and 0` is 1. Parentheses override all of it.

`and` and `or` short-circuit: the right side only runs when the
left side hasn't already decided the answer. That makes guards
like this safe when `x` is 0, and a function call on the skipped
side doesn't run at all:

```
print(x != 0 and 10 / x > 1)
```

The three words are reserved — you can't use them as variable or
function names, and a missing operand (`x = 1 and`, `print(not)`)
is a compile error. Names that merely contain them are fine:
`android`, `nothing`, and `orchard` are ordinary variables. (New
on the development branch; it ships with the next monthly release,
not in 0.2.0.)

## Conditionals

```
if score >= 90:
    print("A")
else if score >= 75:
    print("B")
else if score >= 60:
    print("C")
else:
    print("D")
```

Non-zero is true. Chains use `else if`, spelled out — there is no
`elif`, and writing it is a compile error. The final `else` is
optional, and so are parentheses around the condition:
`if (x > 0):`, `else if (x == 0):`, and `while (i < 10):` all work,
same as without them. (New on the development branch; it ships with
the next monthly release, not in 0.2.0.)

## Loops

```
i = 1
while i <= 3:
    print(i)
    i = i + 1
```

Condition checked before each pass, so the body can run zero times.
No `for`, no `break`/`continue` yet — use a condition variable to
leave early.

## Functions

`def`, top level only, defined before they're called:

```
def double(n):
    return n * 2

print(double(21))
```

Parameters are locals, filled in argument order. `return expression`
ends the call with that value. Calls work inside expressions or as
statements on their own (return value discarded). Recursion works:

```
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

print(factorial(5))
```

Functions can call earlier-defined functions. Locals must be assigned
before they're read, and assigning a name inside a function always
makes it local, even if a global shares the name; reading a name that
isn't a parameter or local reads the global. Caps: 15 parameters, 15
locals. Reach the end without `return` and the function returns 0.
Zero parameters is fine.

`return` outside a function is an error.

## Errors

If the compiler can't make sense of the program — syntax error, bad
indentation, call to an undefined function, wrong argument count,
redefined function, nested `def`, unterminated text literal, `return`
outside a function, or later-version syntax like `for`/`elif` — it
exits non-zero, prints `zandp: error` to stderr, and writes nothing
to stdout. Check the exit code before running the output. Seriously,
that one bites people.

## Limitations in 0.2.0

- Compiler hosts are x86-64 Linux, Windows, macOS. No native ARM64
  host yet; Linux/macOS ARM64 are cross-compile targets. Android and
  iOS aren't supported.
- Verification is uneven, and we flag it where it matters: Linux
  x86-64 native-tested, Linux ARM64 under qemu-aarch64, Windows under
  Wine, macOS structurally checked only, never run on a Mac.
- Integers are signed 64-bit.
- No floats, lists, dicts, classes, imports, `for`, `elif`, or
  string variables. (`else if` and `and`/`or`/`not` are on the
  development branch, not in 0.2.0.)
- Functions must be defined before use, at the top level only.
- Reading an undefined variable gives 0.
- Locals must be assigned before use; at most 15 parameters and 15 locals
  per function, 64 functions, 256 global variables.
- Names are at most 15 characters.
- Generated programs are limited to under 61,440 bytes; source text to
  256 KiB.
