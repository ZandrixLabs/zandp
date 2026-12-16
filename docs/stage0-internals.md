# How the stage-0 compiler works

The stage-0 compiler is a single Linux x86-64 executable, 4,886 bytes,
hand-written in machine code. Its source is `src/stage0-listing.txt`: every
instruction written out as hex bytes with the mnemonic in a comment.
`src/stage0.hex` is the same bytes as plain hex text, and the `zandp`
binary attached to each release is that hex transcribed to binary.

## Transparency note

No C, Python, assembler, or compiler encoded any instruction in stage-0.
Two mechanical aids were used, and they are worth stating plainly:

- `tools/resolve_labels.py` reads the listing, computes label
  offsets, jump displacements, and label addresses (the `@` tokens in the
  listing), checks that short jumps fit in a signed byte, concatenates the
  hand-encoded hex, and writes `src/stage0.hex`. It does not encode
  instructions; every opcode and ModRM byte was written by hand in the
  listing.
- Converting `stage0.hex` to the `zandp` binary is a hex-to-binary
  transcription (a `perl` one-liner in the README, or `xxd -r -p` where
  available).

Debugging used `strace`, `objdump` disassembly of the hand-encoded bytes,
and shell test scripts. None of those produced compiler bytes.

## Building the compiler

```
perl -ne 's/[^0-9a-fA-F]//g; print pack("H*", $_)' src/stage0.hex > zandp
chmod +x zandp
```

## What the compiler does

`zandp` reads the whole ZandP program from standard input, compiles it in
one pass, and writes a complete ELF executable to standard output:

```
./zandp < program.zp > program
chmod +x program
./program
```

The compiler is a recursive-descent parser that emits x86-64 code as it
parses. Expressions leave their value in `rax`; binary operators push the
left side, evaluate the right side into `rcx`, then combine. `if` and
`while` emit conditional jumps whose displacements are patched once the
block end is known. A `def` emits a jump over the function body, records
the body's address, and compiles the body with a stack frame: parameters
are read from above the frame pointer, locals from below it, which is what
makes recursion work. Global variables live at fixed addresses in the
generated program.

Every generated program starts with a small runtime, copied from a
template inside the compiler: print a signed 64-bit integer, print a text
literal, and the division-by-zero error path. The generated executable is
standalone; it needs no interpreter, libraries, or ZandP installation.

## Memory layout

The compiler loads at `0x400000` as one read/write/execute segment. Its
buffers sit in the zero-filled tail of the segment: source text at
`0x410000`, the output ELF at `0x450000`, symbol tables at `0x490000`
onwards. Generated programs also load at `0x400000`, with global variables
at `0x410000`. That is why generated programs are limited to under
61,440 bytes: the code must not reach the variable area.

## Limits that come from this design

- At most 256 global variables, 64 functions, 15 parameters per function,
  and 15 local variables per function (parameters not counted).
- Names are at most 15 characters, because symbol table entries store
  16-byte zero-padded names.
- Source text is at most 256 KiB.
- One pass, no optimization: the generated code is correct, not clever.

## Next step

Stage-0 exists to bootstrap. Once ZandP can read and write files and work
with byte arrays, the compiler gets rewritten in ZandP itself and compiled
by stage-0. From that point the language is self-hosting and stage-0 is
only kept as the historical seed.
