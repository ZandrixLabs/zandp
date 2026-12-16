# ZandP language reference (0.1.0)

This describes the language as implemented by the stage-0 compiler in
version 0.1.0. It is a small subset of a Python-like syntax, on purpose:
the compiler was hand-written in x86-64 machine code, so the language grows
as the compiler does.

Compiling a program:

```
./zandp < program.zp > program
chmod +x program
./program
```

The compiler reads source from standard input and writes a Linux x86-64 ELF
executable to standard output.

## Program structure

A program is a sequence of statements, one per line. Blocks are defined by
indentation, exactly 4 spaces per level (no tabs). Block headers end with
`:`. There are no braces and no semicolons.

`#` starts a comment that runs to the end of the line. Blank lines are
ignored.

```
# a comment
x = 5

print(x)
```

## Values

There are two kinds of value:

- Signed 64-bit integers. These can be stored in variables and used in
  expressions.
- Text literals, written in double quotes. In this version text can only be
  printed; it cannot be stored in a variable.

## Variables

Variables are created by assignment:

```
x = 5
x = x + 1
print(x)
```

Reading a variable that was never assigned gives 0; it is not an error.
Names are at most 15 characters long.

Variables assigned at the top level are global. Variables assigned inside a
function are local to that function (see Functions).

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

Arithmetic operators, tightest binding first:

1. `*`, `/`, `%`
2. `+`, `-`
3. Comparisons: `==`, `!=`, `<`, `>`, `<=`, `>=`

Parentheses group as usual, and `-` can be used as a unary minus:

```
print(2 + 3 * 4)
print((2 + 3) * 4)
print(-5 + 3)
```

Division and remainder follow the x86-64 convention:

- `/` truncates toward zero: `7 / 2` is `3`, `-7 / 2` is `-3`.
- `%` is a remainder with the sign of the dividend: `7 % 2` is `1`,
  `-7 % 2` is `-1`.

Dividing or taking a remainder by zero ends the running program with exit
code 1 and an error message, rather than producing a value.

Comparisons produce the integer 1 when true and 0 when false, and can be
used anywhere an integer can:

```
print(3 < 5)
print(3 == 5)
```

This prints `1` and then `0`.

There are no `and`, `or`, or `not` operators in this version. Combine
conditions with nested `if` statements, or with arithmetic on 1/0 values.

## Conditionals

```
if x > 0:
    print("positive")
else:
    print("not positive")
```

Any non-zero value counts as true. The `else` part is optional. There is no
`elif`; nest an `if` inside the `else` block instead.

## Loops

```
i = 1
while i <= 3:
    print(i)
    i = i + 1
```

The condition is checked before each iteration, so the body may run zero
times. There is no `for` loop and no `break` or `continue` in this version;
use a condition variable to leave a loop early.

## Functions

Functions are defined with `def`, at the top level only, and must be defined
before they are called:

```
def double(n):
    return n * 2

print(double(21))
```

- Parameters are local variables, filled from the arguments in order.
- `return expression` ends the call and gives back the value.
- A call can appear inside an expression or as a statement on its own
  (in which case the returned value is discarded).
- Recursion works:

```
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

print(factorial(5))
```

- Functions can call other functions that were defined earlier.
- Local variables must be assigned before they are read. Assigning a name
  inside a function always makes it local, even if a global with the same
  name exists; reading a name that is not a parameter or local reads the
  global. A function may have at most 15 parameters and 15 local variables.
- A function that reaches the end of its body without `return` returns 0.
  Functions may take zero parameters.

`return` outside a function is an error.

## Errors

If the compiler cannot understand the program — a syntax error, bad
indentation, a call to a function that was never defined, the wrong number
of arguments, a redefined function, a nested `def`, an unterminated text
literal, `return` outside a function, or syntax from a later version of
the language such as `for` or `elif` — it exits with a non-zero code,
prints `zandp: error` to standard error, and writes nothing to standard
output. Check the compiler's exit code before running its output.

## Limitations in 0.1.0

- Linux x86-64 only.
- Integers are signed 64-bit.
- No floats, lists, dicts, classes, imports, `for`, `elif`,
  `and` / `or` / `not`, or string variables.
- Functions must be defined before use, at the top level only.
- Reading an undefined variable gives 0.
- Locals must be assigned before use; at most 15 parameters and 15 locals
  per function, 64 functions, 256 global variables.
- Names are at most 15 characters.
- Generated programs are limited to under 61,440 bytes; source text to
  256 KiB.
