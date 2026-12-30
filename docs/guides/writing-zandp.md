---
title: Writing ZandP
---

# Writing ZandP

A tour of the language as it stands in 0.2.0. Exact rules live in
the [language reference](../language-reference.md); this page is the
friendlier version.

## Values

Two kinds of value. Signed 64-bit integers go in variables and
expressions. Text literals in double quotes can be printed, but not
stored in a variable yet. That one's coming.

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

Divide by zero and the program stops: exit code 1, error message.
No silent garbage value.

## Variables

Assignment creates a variable. No declarations, no types to write
down.

```
limit = 10
limit = limit + 5
print(limit)
```

Read a variable nobody assigned and you get 0, not an error. Known
wart. It's in the reference so it doesn't bite you by surprise.

## Control flow

4-space indentation, headers end with `:`. That's the whole rule.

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

Choices chain with `else if` — spelled out, no `elif`:

```
if score >= 90:
    print("A")
else if score >= 75:
    print("B")
else:
    print("C")
```

Parentheses around a condition are optional too: `if (x > 0):` and
`while (i < 10):` read fine if that's your habit.

Counting loops use `for` over `range`, and `break`/`continue` work
in both kinds of loop:

```
total = 0
for i in range(1, 101):
    total += i
print(total)          # 5050

for i in range(10):
    if i % 2 == 1:
        continue
    if i > 6:
        break
    print(i)          # 0 2 4 6
```

`range` takes one argument (stop), two (start, stop), or three
(start, stop, step, negative steps included). `True` and `False`
are just 1 and 0, so `while True:` with a `break` inside is the
usual endless loop. Augmented assignment (`+= -= *= /= %=`) works
on globals, locals, and parameters.

Conditions combine with `and`, `or`, and `not`, and `and`/`or`
short-circuit — the right side is skipped when the left side
already decides it, so `x != 0 and 10 / x > 1` won't divide by
zero:

```
if x > 0 and x < 10:
    print("small")
```

(The `else if` chain, `and`/`or`/`not`, `for`, `break`/`continue`,
`True`/`False`, and augmented assignment shipped in 0.3.0. Compile errors
also name the line: `zandp: error: line 12`.)

## Functions

```
def double(n):
    return n * 2

def quadruple(n):
    return double(double(n))

print(quadruple(21))
```

Parameters, locals, reading globals, calling themselves — recursion
tested to depth 500. Define before use, top level only. Fall off the
end without a `return` and you get 0.

## What isn't there yet

Floats, classes, and imports are still to come. Text variables, integer lists, dictionaries,
and `input()`/`int()` shipped in 0.4.0. 0.5.0, the latest release, adds exit(code) and file_exists(path). File reading and writing (`read_file`, `write_file`, `write_bytes`) and `args()` are on the development branch, unreleased. The
[reference](../language-reference.md) lists the exact limits. Read
them there rather than discovering them the hard way.
