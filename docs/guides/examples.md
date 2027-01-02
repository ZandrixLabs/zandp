---
title: Examples
---

# Examples

Complete programs live in `examples/` in the
[repository](https://github.com/ZandrixLabs/zandp/tree/main/examples).
Compile any of them the same way:

```bash
./zandp < examples/fibonacci.zp > fibonacci
chmod +x fibonacci
./fibonacci
```

Every example has a `.expected` file beside it with the exact
output it should print, and from a clone of the repository
`tests/run_examples.sh ./zandp` compiles and runs all of them
and checks the output. `input.zp` reads the lines in
`input.stdin` and `args.zp` is run with the arguments in
`args.args` for that check; run them yourself with whatever
input and arguments you like.

## Hello

```
print("Hello, world!")
```

## Factorials by recursion

```
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

i = 0
while i <= 10:
    print(factorial(i))
    i = i + 1
```

## First 15 Fibonacci numbers

```
a = 0
b = 1
i = 0

while i < 15:
    print(a)
    next = a + b
    a = b
    b = next
    i = i + 1
```

## Count and classify

`count.zp` is the README program: loop, condition, and a function,
printing odd/even for 1 to 10 and then `42`.

## Reading input

`input.zp` reads a name and a number (0.4.0). `input()` takes no
prompt argument, so the program prints its own prompts; at end of input it returns empty
text, and `int()` of that is a runtime error rather than a made-up
number:

```zandp
print("name?")
name = input()
print("number?")
n = int(input())
print("hello " + name)
print(n * 2)
```

## Grades with else if

`grades.zp` chains conditions with `else if`, with an `or` guard
for scores outside 0-100 (0.4.0):

```
def grade(score):
    if score < 0 or score > 100:
        print("?")
    else if score >= 90:
        print("A")
    else if score >= 75:
        print("B")
    else if (score >= 60):
        print("C")
    else:
        print("D")
```

## For loops, break, and continue

`for_range.zp` sums 1 to 100 with `for` and `+=`, skips odd numbers
with `continue`, and stops a search with `break` (0.4.0).

## Dictionaries

`dicts.zp` builds a dictionary of scores, updates and adds entries,
then walks the keys in insertion order with `for k in scores:`
(0.4.0):

```
scores = {"ada": 95, "grace": 88, "alan": 72}
scores["grace"] = 91
scores["edsger"] = 85

for name in scores:
    print(name)
    print(scores[name])
```

## Lists

`lists.zp` builds a list of integers, appends to it, assigns
through an index, pops the last element, and sums what is left
by walking the indexes with `while` — `for` does not iterate a
list directly yet (0.4.0):

```
xs = [10, 20, 30]
append(xs, 40)
xs[1] = 99
print(len(xs))
print(xs[-1])
print(pop(xs))
```

## Text

`text.zp` joins text with `+`, indexes it from both ends, and
uses `ord`, `chr`, `substr`, `str`, and `int` (0.4.0):

```
name = "Zand" + "P"
print(name)
print(name[0])
print(substr("hello", 1, 3))
print(str(6 * 7) + "!")
```

## Files

`files.zp` writes a file in the current directory, checks it is
there with `file_exists` (0.5.0), reads it back, and writes raw
bytes with `write_bytes`. `read_file`, `write_file`, and
`write_bytes` are on the development branch, unreleased, so this
one needs a compiler built from that branch:

```
path = "zandp-example.txt"
n = write_file(path, "hello from a file")
print(n)
print(file_exists(path))
print(read_file(path))
```

## Command-line arguments

`args.zp` prints the arguments it was run with, one per line
(development branch, unreleased). `args()` leaves the program
name out:

```bash
./zandp < examples/args.zp > args
chmod +x args
./args one two three
```

```
xs = args()
print(len(xs))
i = 0
while i < len(xs):
    print(xs[i])
    i = i + 1
```
