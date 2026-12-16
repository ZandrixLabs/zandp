---
title: Examples
---

# Examples

Complete programs live in the `examples/` folder of the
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

The `count.zp` example combines a loop, a condition, and a function —
it's the program from the README, printing whether each number from 1
to 10 is odd or even, then `42`.
