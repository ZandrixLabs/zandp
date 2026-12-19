# ZandP evolution prototype (Stream C)

A working prototype of the new-syntax direction, kept separate from
the released language. Nothing here changes 0.2.0 or `main`; this is
for trying the syntax against a real compiler before we commit to it.

The compiler is one Python file for now. It lexes, parses to an AST,
runs a semantic check (names, scope, types, arity, `hand` on every
path), then emits x86-64 assembly and assembles/links it with the
system `as` and `ld`. What comes out is a standalone native ELF
binary, no libc, no interpreter. The prototype compiler being Python
is a starting point, not the destination; self-hosting comes later
and we are not claiming it here.

## Trying it

Needs Python 3 and GNU `as`/`ld` on Linux x86-64.

```
python3 compiler.py examples/fibonacci.zpe -o fib
./fib
python3 compiler.py examples/classify.zpe -o classify --emit-asm classify.s
./classify
```

## What's in here

- `GRAMMAR.md` — the grammar this prototype implements, with the
  semantics and the list of what is not implemented yet. The Stream B
  spec was not available when this started, so the keywords are our
  proposal, documented so they can be argued with.
- `compiler.py` — lexer, parser, checker, code generator, CLI.
- `examples/` — `hello.zpe`, `fibonacci.zpe`, `classify.zpe`.
- `tests/test_prototype.py` — compile-and-run tests plus rejection
  tests for bad programs. Run with
  `python3 -m unittest discover -s tests -v`.
- `benchmarks/` — `run_benchmarks.py` plus the generated
  `BENCHMARKS.md` and `results.json`. Same algorithms against C,
  Python, and the released ZandP 0.2.0 binary, compile time and run
  time kept separate.

## Honest limits

Code generation is unoptimised stack code, the way a first compiler
usually is. Compile time includes Python startup plus `as`/`ld`, so
it is nowhere near the released compiler's compile time, and the
benchmark file says so in numbers rather than hiding it. Only Linux
x86-64 output so far. Whole numbers, truth values, text literals for
`show`, functions and recursion, `when`/`otherwise`, `repeat while`,
and `sweep` loops are in; most of the language is not yet.

— Compiler team
