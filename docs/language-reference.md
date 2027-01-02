# ZandP language reference (0.5.0)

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
depends on the variant: ELF for Linux, PE for Windows, Mach-O for
macOS, on x86-64 or ARM64. There are six native variants, named
`zandp-<os>-<arch>`; [Installation](installation.md)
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

Four kinds on the development branch. Signed 64-bit integers,
text in double quotes, lists of integers, and dictionaries with
text keys. In 0.2.0 there are only integers and text literals you
can print. Text, lists, and dictionaries are values like any other
in 0.4.0: store
them in variables, pass them to functions, return them.

```
s = "hello"
print(s)
print(len(s))      # 5
print(s + " world")
print(s[1])        # e
print(s[-1])       # o
print(ord(s))      # 104
```

`len(s)` is the byte length. `s + t` concatenates; adding text to
an integer is a runtime type error. Indexing is 0-based, negative
indexes count from the end, and an out-of-bounds index stops the
program with `zandp: runtime error: index out of bounds` and exit
code 1. Indexing gives a one-character text; `ord(s)` gives the
first byte as a number. Comparisons on text compare by content,
byte by byte. Text compared with an integer is never equal;
ordering text against an integer is a runtime type error. Empty
text is false in a condition, non-empty is true. There are no
methods yet.

Three more text builtins shipped in 0.4.0. `chr(n)` is
the inverse of `ord`: an integer from 0 to 255 becomes one-byte
text, and anything outside that range is a runtime index error.
`str(x)` is the inverse of `int()`: text stays itself, an integer
becomes its decimal text (`str(0 - 7)` is `"-7"`), and a list or
dictionary is a type error. `substr(s, start, count)` gives the
slice of `s` beginning at `start` with at most `count` bytes.
Start and count clamp to the text instead of erroring, so
`substr("hello", 3, 99)` is `"lo"` and a start past the end gives
empty text.

Lists hold integers for now — putting text or another list in one
is a runtime type error. A literal is `[1, 2, 3]`, `[]` is empty,
and a trailing comma is allowed. Elements are evaluated left to
right.

```
xs = [10, 20, 30]
print(len(xs))     # 3
print(xs[0])       # 10
print(xs[-1])      # 30
xs[1] = 99
append(xs, 40)
print(pop(xs))     # 40
```

Indexing works the way text indexing does: 0-based, negative from
the end, out of bounds is the same runtime error. `xs[i] = v`
assigns through the index; only a named variable can be assigned
that way, and `xs[i] += v` doesn't work yet. `append(xs, v)` adds
to the end in place and returns the list, so it works as a
statement or inside an expression. `pop(xs)` removes and returns
the last element; popping an empty list is an index error.
Assignment aliases: `ys = xs` makes both names point at the same
list, so appending through `ys` or assigning `ys[0]` is visible
through `xs`, and the same goes for a list passed to a function.
An empty list is false in a condition, a non-empty one is true,
even `[0]`.

On the development branch, unreleased: `sort(xs)` sorts an
integer list in place, ascending, and returns the list, so
aliases see the new order. `contains(xs, v)` is 1 when `v` is
in the list and 0 when it isn't. It also works on a text list
(the kind `args()` and `split` return), comparing text by
content, and on a dictionary, where it answers like
`has(d, key)`. The value kind has to match the container;
anything else is a runtime type error.

What lists don't do yet: `print(xs)` is a runtime type error
(print elements, or `len(xs)`), `xs + ys` doesn't concatenate,
and ordering two lists with `<` is a type error. Comparing lists
with `==` compares identity, not contents: `xs == xs` is 1, two
separate `[1]` literals are not equal. A list compared with an
integer or text is never equal, same as text against an integer.
There's no slicing and no iterating over a list directly — `for`
takes `range(...)` or a dictionary (below), so walk list indexes
with `while` for now.

Dictionaries map text keys to values of any kind. A literal is
`{"b": 2, "a": 1}`, `{}` is empty, and a trailing comma is
allowed. Keys and values are expressions, evaluated left to
right; a key that isn't text is a runtime type error. Writing the
same key twice in a literal keeps the last value.

```
d = {"b": 2, "a": 1}
print(len(d))      # 2
print(d["b"])      # 2
d["c"] = 3
d["b"] = 20
print(has(d, "a")) # 1
print(has(d, "zz")) # 0
```

`d[key]` reads and `d[key] = v` writes; as with lists, only a
named variable can be assigned through an index, so
`d["nested"]["x"] = v` doesn't work — pull the nested value into a
variable first. Reading a key that isn't there stops the program
with `zandp: runtime error: missing key` and exit code 1; use
`has(d, key)` when a key might be absent. Keys compare by
content, so a key built by concatenation finds the same entry as
the literal. Assignment aliases like lists: two names, or a
function parameter, share one dictionary and see each other's
changes, including when it grows. An empty dictionary is false in
a condition, a non-empty one is true. `==` compares identity,
same as lists, and a dictionary compared with another kind is
never equal. `print(d)`, `d + d`, and ordering dictionaries with
`<` are runtime type errors.

On the development branch, unreleased: `keys(d)` returns the
keys as a text list in insertion order, and `values(d)` returns
the values in the same order. Lists hold one kind, so every
value has to be an integer, giving an integer list, or every
value text, giving a text list; mixed values, or values of any
other kind, are a runtime type error. An empty dictionary gives
an empty integer list from `values` and an empty text list from
`keys`. Both lists are fresh copies; changing them doesn't
change the dictionary.

`len`, `ord`, `append`, `pop`, `has`, `int`, `input`, `chr`,
`str`, `substr`, `exit`, `file_exists`, `read_file`,
`write_file`, `write_bytes`, `args`, `abs`, `min`, `max`,
`upper`, `lower`, `strip`, `split`, `replace`, `sort`,
`contains`, `keys`, and `values` are builtin
names when
followed by
`(`. Without the parenthesis
they're ordinary variables, so `append = 5` works; a function
with one of those names can't be called, the builtin wins.

## Numbers and text helpers

On the development branch, unreleased: `abs(n)`, `min(a, b)`,
and `max(a, b)` work on integers; anything else is a runtime
type error. `abs` of the most negative integer wraps back to
itself, because there is no wider integer to hold the result.

`upper(s)` and `lower(s)` return a copy of the text with ASCII
letters changed in case; every other byte is copied as-is, and
the argument is not modified. `strip(s)` returns a copy with
spaces, tabs, newlines, and carriage returns removed from both
ends.

`split(s, separator)` returns the parts of `s` between
non-overlapping occurrences of the separator, as a list of text
of the same kind `args()` returns: `len`, indexing, and `pop`
give text, and `append` and index assignment are type errors.
`split("a,,b", ",")` has three parts and the middle one is
empty; a separator that never occurs gives one part, the text
itself. `replace(s, old, new)` returns a copy with every
non-overlapping occurrence of `old` replaced by `new`, so
`replace("aaa", "aa", "b")` is `"ba"`. An empty separator in
`split`, or an empty `old` in `replace`, stops the program with
`zandp: runtime error: empty separator` and exit code 1.

## Input and conversion

In 0.4.0, `input()`
reads one line from standard input and returns it as text, without
the newline at the end. It takes no arguments — there is no prompt
argument, so print a prompt yourself first if you want one, and
`input("name")` is a compile error. A carriage return before the
newline is stripped too, so CRLF input reads the same as LF. At
end of input, `input()` returns empty text instead of stopping
the program; it keeps returning empty text if you call it again. A
final line with no newline is returned as-is. Lines can be long —
the buffer doubles as it fills — and nothing past the newline is
consumed, so consecutive calls read consecutive lines.

```zandp
name = input()
print("hello " + name)
```

`int(x)` converts a value to an integer. An integer converts to
itself. Text is parsed strictly: spaces or tabs may surround it,
then an optional `+` or `-`, then one or more digits, and nothing
else. So `int("42")` is 42, `int("  -7 ")` is -7, and
`int("9223372036854775807")` and `int("-9223372036854775808")`
are the ends of the range. Empty text, a bare sign, junk after the
digits (`int("12a")`, `int("4 2")`), and values outside the signed
64-bit range stop the program with
`zandp: runtime error: invalid integer` and exit code 1. A list
or a dictionary is a type error, the same as `len(5)`. That makes
the usual read-a-number pattern:

```zandp
n = int(input())
print(n * 2)
```

At end of input that is `int("")`, so it stops with the
invalid-integer error rather than inventing a number.

`True` and `False` are integer literals, 1 and 0. There is no
separate boolean type, so `print(True)` prints `1`, `True + True`
is 2, and they combine with comparisons and `and`/`or`/`not` like
any other integer. Both words are reserved; `Truex` and lowercase
`true` are ordinary names. (New in 0.3.0.)

## Ending a program

In 0.5.0,
`exit(code)` ends the program right there with the given exit
code. The code is an integer from 0 to 255. `exit` never returns,
so it works as a statement or inside an expression, and nothing
after it runs:

```zandp
print("before")
exit(3)
print("after")   # never printed; the program exits with code 3
```

Output printed before the call is already out — print writes
straight to stdout, there is no buffer to flush. A code that
isn't an integer is a runtime type error, and a code outside
0-255 stops the program with
`zandp: runtime error: exit code out of range`; both errors exit
with code 1. The wrong number of arguments, `exit()` or
`exit(1, 2)`, is a compile error like the other builtins. There
is no separate boolean type, so `exit(True)` exits with code 1,
same as `exit(1)`. Reaching the end of the program without
calling `exit` still exits with code 0.

## Checking whether a file is there

In 0.5.0,
`file_exists(path)` returns 1 when the path exists and 0 when it
does not. A directory counts as existing, so this answers "is
something there", not "is it a regular file". An empty path and a
path the operating system cannot check also give 0; there is no
separate error for those. The path is handed to the operating
system as a C string, so a NUL byte inside the text ends the path
there — `file_exists("a" + chr(0) + "b")` checks `"a"`. Anything
that isn't text is a runtime type error, and the wrong number of
arguments is a compile error, like the other builtins.

```zandp
if file_exists("input.zp"):
    print("found it")
else:
    print("not there")
```

## Reading and writing files

These four builtins were cut from 0.5.0 and are on the
development branch, unreleased, as the first work of
self-hosting. 0.5.0 is still the latest release.

`read_file(path)` returns the whole file as text, byte for
byte, NUL bytes included, so `len` of the result is the file
size. A missing or unreadable file stops the program with
`zandp: runtime error: cannot read file` and exit code 1; a
directory counts as unreadable. Check first with `file_exists`
if a missing file is expected rather than an error.

`write_file(path, text)` creates the file if it is not there
and truncates it if it is, writes the text, and returns the
number of bytes written. `write_bytes(path, list)` does the
same from an integer list, one byte per element, which is how
a program writes binary output. Every element is checked to be
0-255 before the file is opened: an element outside that range
stops the program with
`zandp: runtime error: byte out of range` and exit code 1, and
an existing file at that path is left untouched. A file that
cannot be created or written is
`zandp: runtime error: cannot write file`, exit code 1; a
write that fails partway can leave a partial file. New files
are created mode 0644 where the system has file modes.

```zandp
n = write_file("out.txt", "hello\n")
print(n)                 # 6
print(read_file("out.txt"))
m = write_bytes("out.bin", [72, 105, 0, 255])
print(m)                 # 4
```

Paths go to the operating system as C strings, same as
`file_exists`, so a NUL byte in the text ends the path there.
Anything that isn't text for the path, text for `write_file`'s
second argument, or an integer list for `write_bytes`'s is a
runtime type error. The wrong number of arguments is a compile
error, like the other builtins.

## Command-line arguments

`args()` returns the arguments the program was run with, the
program name excluded, as a list of text:

```zandp
xs = args()
print(len(xs))
if len(xs) > 0:
    print(xs[0])
```

Integer lists only hold integers, so this is its own kind of
list. `len(xs)`, `xs[i]` (0-based, negative from the end, out
of bounds is a runtime error), and `pop(xs)` work and give
back text, and an empty argument list is false in a condition.
`append` and index assignment on it are runtime type errors,
printing the list itself is a type error, and `==` compares
identity, same as the other lists. Each `args()` call builds a
fresh list of fresh texts, so popping one call's list does not
change another's. `args` takes no arguments; `args(1)` is a
compile error.

On Linux and macOS the arguments are the operating system's,
exactly as passed, empty strings included. On Windows the
command line is one string and we split it ourselves: spaces
and tabs separate tokens, a token that starts with a double
quote runs to the closing quote with the quotes left out, and
backslashes are ordinary characters. That covers the usual
cases but is not the full Windows quoting rules.

## Variables

Variables are created by assignment:

```
x = 5
x = x + 1
print(x)
```

Reading a variable that was never assigned gives 0. Not an error —
a wart we know about. Names cap out at 15 characters.

Augmented assignment updates a variable in place: `+=`, `-=`,
`*=`, `/=`, and `%=` (development branch). The right side is a
whole expression, so `x *= 2 + 3` multiplies `x` by 5, and
`x /= 0` stops the program the same way `x / 0` does. It resolves
the name the way a read does — parameter, then local, then global —
so inside a function `counter += 1` updates a global `counter`
unless a local or parameter already has that name, and an
unassigned global starts from 0. Plain `=` still creates a local
inside a function; `+=` does not. The operator is one token:
`x + = 1` is an error, and so is chaining, `x += y += 1`.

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
`android`, `nothing`, and `orchard` are ordinary variables. The
same goes for the other reserved words: `True`, `False`, `break`,
`continue`, `for`, `in`, and `range`. (New in 0.3.0.)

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
same as without them. (New in 0.3.0.)

## Loops

```
i = 1
while i <= 3:
    print(i)
    i = i + 1
```

Condition checked before each pass, so the body can run zero times.

`break` leaves the innermost loop and `continue` skips to its next
pass (development branch). Both work in `while` and `for`, nested
loops included, and using either outside a loop is a compile
error:

```
i = 0
while True:
    i += 1
    if i == 3:
        continue
    if i > 5:
        break
    print(i)
```

That prints 1, 2, 4, 5.

`for` loops over `range`, with one, two, or three arguments
(development branch):

```
for i in range(5):          # 0 1 2 3 4
    print(i)
for i in range(2, 6):       # 2 3 4 5
    print(i)
for i in range(0, 10, 3):   # 0 3 6 9
    print(i)
for i in range(5, 0, -2):   # 5 3 1
    print(i)
```

The arguments are evaluated once, left to right, before the loop
starts, so changing a variable they came from inside the body does
not change the iteration. A step of 0 is an empty loop, not an
error. The loop variable is an ordinary variable — global at the
top level, local inside a function unless a parameter already has
the name — assigned at the top of every pass. Assigning to it in
the body does not affect the next pass, and an empty range leaves
it untouched, which also means it keeps its last value after the
loop.

`for` also walks a dictionary's keys, in insertion order —
overwriting a key keeps its original position (development
branch):

```
d = {"b": 2, "a": 1}
d["a"] = 10
for k in d:        # b, then a
    print(k)
    print(d[k])
```

The keys are snapshotted when the loop starts. Adding keys in the
body doesn't change which keys get visited, and overwriting a
value doesn't either, but reading `d[k]` in the body sees the
current value. `break` and `continue` work, the loop variable
keeps its last value after the loop, and an empty dictionary
leaves it untouched. The iterable can be any expression that
evaluates to a dictionary. Anything else — a list, an integer,
text — is a runtime type error; iterating over a list directly
isn't supported yet.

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
or `break` outside where it belongs, or later-version syntax like
`elif` — it exits with code 1, prints `zandp: error: line N` to
stderr with the source line where it got stuck, and writes nothing
to stdout (the line number is on the development branch; 0.2.0
prints just `zandp: error`). Check the exit code before running the
output. Seriously, that one bites people. There is still only one
message for every error — the line number is the whole diagnosis
for now.

## Limitations in 0.3.0

- Six native variants: Linux, Windows, and
  macOS on x86-64 and ARM64. Android and iOS aren't supported, and
  there's no 32-bit build.
- Verification is uneven, and we flag it where it matters: Linux
  x86-64 native-tested, Linux ARM64 under qemu-aarch64, Windows
  x86-64 under Wine, Windows ARM64 through a qemu PE harness with
  kernel32 stubs, macOS structurally checked only, never run on a Mac.
- Integers are signed 64-bit.
- No floats, classes, imports, or `elif` yet. Text variables,
  integer lists, dictionaries, and `input()`/`int()` shipped in 0.4.0. (0.3.0 control flow — `else if`, `and`/`or`/`not`,
  `True`/`False`, `break`/`continue`, `for` over `range`, augmented
  assignment, error line numbers — ships in 0.3.0.)
- Functions must be defined before use, at the top level only.
- Reading an undefined variable gives 0.
- Locals must be assigned before use; at most 15 parameters and 15 locals
  per function, 64 functions, 256 global variables.
- Names are at most 15 characters.
- Generated programs are limited to under 61,440 bytes (258,048 bytes
  on Linux x86-64 in unreleased development builds, where globals
  moved to make room for the self-hosted compiler); source text to
  256 KiB.
