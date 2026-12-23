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

`input.zp` reads a name and a number (development branch, next
monthly release). `input()` takes no prompt argument, so the
program prints its own prompts; at end of input it returns empty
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
for scores outside 0-100 (0.3.0, unreleased until 24 December 2026
10:00 Asia/Riyadh):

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
with `continue`, and stops a search with `break` (0.3.0, unreleased
until 24 December 2026 10:00 Asia/Riyadh).

## Dictionaries

`dicts.zp` builds a dictionary of scores, updates and adds entries,
then walks the keys in insertion order with `for k in scores:`
(0.3.0, unreleased until 24 December 2026 10:00 Asia/Riyadh):

```
scores = {"ada": 95, "grace": 88, "alan": 72}
scores["grace"] = 91
scores["edsger"] = 85

for name in scores:
    print(name)
    print(scores[name])
```
