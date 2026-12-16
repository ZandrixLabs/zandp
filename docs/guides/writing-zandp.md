---
title: Writing ZandP
---

# Writing ZandP

This is a tour of the language as it exists in version 0.1.0. For the
exact rules, see the [language reference](../language-reference.md).

## Values

There are two kinds of value. Signed 64-bit integers can be stored in
variables and used in expressions. Text literals, in double quotes, can
be printed — in this version they can't be stored in a variable yet.

```
print("text with escapes: \n \t \\ \"")
print(123)
```

## Arithmetic and comparisons

`+ - * / %` work with the usual precedence, parentheses group things,
and unary minus negates. Comparisons `== != < > <= >=` produce 1 or 0.

```
print(2 + 3 * 4)     # 14
print((2 + 3) * 4)   # 20
print(-7 / 2)        # -3, division truncates toward zero
print(-7 % 2)        # -1, remainder keeps the sign of the left side
print(3 < 5)         # 1
```

Dividing or taking a remainder by zero stops the program with exit
code 1 and an error message.

## Variables

Assignment creates a variable. There are no declarations and no types
to write down.

```
limit = 10
limit = limit + 5
print(limit)
```

Reading a variable that was never assigned gives 0 instead of an error —
a known wart of this version, written down in the reference.

## Control flow

Blocks are 4-space indentation, headers end with `:`. That's the whole
rule.

```
i = 1
while i <= 10:
    if i % 2 == 0:
        print(i)
        print("is even")
    else:
        print(i)
        print("is odd")
    i = i + 1
```

There is no `for` or `elif` yet, and no `break` or `continue`. Loops are
`while`, choices are `if`/`else`.

## Functions

```
def double(n):
    return n * 2

def quadruple(n):
    return double(double(n))

print(quadruple(21))
```

Functions take parameters, have their own local variables, can read
globals, and can call themselves — recursion was tested to depth 500.
They must be defined before use and only at the top level. Falling off
the end of a function returns 0.

## What isn't there yet

Floats, lists, dicts, classes, imports, `for`, `elif`, `and`/`or`/`not`,
and string variables are all still to come. The
[reference](../language-reference.md) lists the exact limits of this
version — I'd rather you read them there than discover them by surprise.
