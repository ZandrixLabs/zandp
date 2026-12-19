# Proposed core grammar (Stream C prototype)

This is the grammar the prototype in this folder actually implements.
It was written for the prototype because the Stream B specification
was not available when this work started, so treat the keywords as a
proposal to argue with, not as settled language design. What we were
aiming for: read a program aloud and it roughly says what it does,
without copying Python, Go, C, or Rust keywords.

```zandp
shape fib takes (n: whole) yields whole {
    when n < 2 {
        hand n
    }
    hand fib(n - 1) + fib(n - 2)
}

entry {
    hold total: whole be 0
    sweep i from 1 through 10 {
        grow total by i
    }
    show total
    show fib(15)
}
```

## Grammar (EBNF)

```ebnf
program     = { shape } entry { shape } ;
shape       = "shape" name "takes" "(" [ param { "," param } ] ")"
              "yields" ( type | "nothing" ) block ;
param       = name ":" type ;
entry       = "entry" block ;
block       = "{" { statement } "}" ;

statement   = hold | set | grow | shrink | show | when | repeat
            | sweep | hand | leave | skip | call-statement ;
hold        = "hold" name [ ":" type ] "be" expression ;
set         = "set" name "to" expression ;
grow        = "grow" name "by" expression ;
shrink      = "shrink" name "by" expression ;
show        = "show" expression ;
when        = "when" expression block
              [ "otherwise" ( block | when ) ] ;
repeat      = "repeat" "while" expression block ;
sweep       = "sweep" name "from" expression
              ( "through" | "upto" ) expression
              [ "step" expression ] block ;
hand        = "hand" [ expression ] ;
leave       = "leave" ;              (* break *)
skip        = "skip" ;               (* continue *)

type        = "whole" | "truth" ;
expression  = or-expr ;
or-expr     = and-expr { "or" and-expr } ;
and-expr    = not-expr { "and" not-expr } ;
not-expr    = "not" not-expr | comparison ;
comparison  = additive [ ("=="|"!="|"<"|"<="|">"|">=") additive ] ;
additive    = term { ("+"|"-") term } ;
term        = unary { ("*"|"/"|"%") unary } ;
unary       = "-" unary | atom ;
atom        = whole-literal | "yes" | "no" | text-literal
            | name [ "(" [ expression { "," expression } ] ")" ]
            | "(" expression ")" ;
```

Comments start with `//`. Semicolons are allowed but never required.
There is no bare `=`; declaration is `hold x be ...`, assignment is
`set x to ...`, and comparison is `==`.

## Semantics in this prototype

- `whole` is a signed 64-bit integer. Overflow wraps, the same way
  the hardware does. Division truncates toward zero; `%` takes the
  sign of the dividend. Dividing by zero traps in hardware (SIGFPE);
  we have not added a friendlier check yet.
- `truth` values are `yes` and `no`. `show` prints them as words.
  Conditions in `when` and `repeat while` must be `truth`; a `whole`
  there is a compile error, not silently truthy.
- `text` literals (`"..."`, escapes `\n \t \\ \" \0`) can be shown.
  They cannot be held in a variable yet; the checker says so.
- Variables are block-scoped. An inner `hold` may shadow an outer
  name; holding the same name twice in one block is an error.
  The type may be written (`hold x: whole be 0`) or inferred.
- `sweep i from a through b` includes `b`; `upto b` excludes it.
  Bounds and step are evaluated once, before the loop starts.
  Sweeps count upward; the step is expected to be positive.
- Shapes may be called before they are defined in the file, and may
  call themselves. At most 6 parameters for now (the register
  argument limit of the prototype calling convention).
- A shape that yields a value must `hand` one on every path the
  checker can see: either the last statement is `hand`, or it is a
  `when`/`otherwise` where both sides end in `hand`. That check is
  deliberately simple and will reject some correct programs; it
  never accepts a program that can fall off the end.
- `and` / `or` short-circuit.

## Not in the prototype

Floats, text variables and operations, lists, records, input, files,
modules, concurrency, generics, error handling, other targets than
Linux x86-64, and any optimisation. The compiler itself is a Python
host program for now; the programs it emits are native ELF binaries
with no libc. Self-hosting is a later phase, not something this
prototype claims.
