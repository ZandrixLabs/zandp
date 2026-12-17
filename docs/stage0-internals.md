# How the stage-0 compiler works

One Linux x86-64 executable, 4,886 bytes, hand-written in machine
code. Source is `src/core/stage0-listing.txt` — every instruction as hex
bytes with the mnemonic in a comment. `src/core/stage0.hex` is the same
bytes as plain hex, and the release binary is that hex transcribed.

## Transparency note

No C, Python, assembler, or compiler encoded any instruction here.
Two mechanical aids were used. Stating them plainly:

- `tools/resolve_labels.py` reads the listing, computes label
  offsets, jump displacements, and label addresses (the `@` tokens in the
  listing), checks that short jumps fit in a signed byte, concatenates the
  hand-encoded hex, and writes `src/core/stage0.hex`. It does not encode
  instructions; every opcode and ModRM byte was written by hand in the
  listing.
- Converting `stage0.hex` to the `zandp` binary is a hex-to-binary
  transcription (a `perl` one-liner in the README, or `xxd -r -p` where
  available).

Debugging was `strace`, `objdump` on the hand-encoded bytes, and
shell test scripts. None of that produced compiler bytes.

Same rule for the 0.2.0 variants below. Every new byte — PE and
Mach-O headers, Windows shims and runtime, macOS syscall numbers,
ARM64 templates and runtimes, the x86-64 emit helpers that produce
ARM64 words — was hand-encoded in `src/fragments/`. Two more
mechanical aids, same kind as the label resolver:

- `tools/make_variants.py` splices the hand-encoded fragments into
  the shared parser/codegen core, relocates absolute address
  constants for a different load base, rewrites absolute disp32
  scalar accesses to RIP-relative form (disp32 cannot reach
  `0x100000000`), rewrites imm32 address add/sub into an imm64
  sequence, patches template-length immediates, and for ARM64
  targets swaps x86 emit sequences for calls to the hand-encoded
  emit helpers. It encodes no instructions; the replacement byte
  sequences it inserts are written out in the script and fragments
  as hand-encoded hex.
- Verification used `file`, `llvm-readobj`/`llvm-otool`/
  `llvm-objdump` disassembly and structure checks, Wine 9.0 for the
  Windows binaries, and qemu-aarch64 8.2 for the Linux ARM64
  programs. Those tools only inspected or ran the bytes. None of
  them produced compiler bytes, and no assembler was used at any
  point.

## Building the compiler

```
perl -ne 's/[^0-9a-fA-F]//g; print pack("H*", $_)' src/core/stage0.hex > zandp
chmod +x zandp
```

## What the compiler does

`zandp` reads the whole program from stdin, compiles it in one pass,
writes a complete ELF to stdout:

```
./zandp < program.zp > program
chmod +x program
./program
```

Recursive-descent parser, emits x86-64 as it parses. Expressions
leave their value in `rax`; binary operators push the left side,
evaluate the right into `rcx`, combine. `if` and `while` emit jumps
patched once the block end is known. A `def` jumps over its body,
records the address, compiles the body with a stack frame —
parameters above the frame pointer, locals below. That's what makes
recursion work. Globals sit at fixed addresses in the output.

Every generated program starts with a small runtime copied from a
template in the compiler: print an integer, print text, division-by-
zero error path. Standalone. No interpreter, no libraries, no ZandP
installation needed to run the result.

## Memory layout

Loads at `0x400000`, one read/write/execute segment. Buffers live in
the zero-filled tail: source at `0x410000`, output ELF at `0x450000`,
symbol tables from `0x490000`. Generated programs load at `0x400000`
too, globals at `0x410000` — hence the 61,440-byte cap. Code mustn't
reach the variable area.

## Limits that come from this design

Caps: 256 globals, 64 functions, 15 parameters and 15 locals per
function (parameters not counted in the locals). Names max 15
characters, because symbol entries store 16-byte zero-padded names.
Source max 256 KiB. One pass, no optimization — generated code is
correct, not clever.

## Operating-system variants (0.2.0)

One shared parser/codegen core; three things vary per host/target:
the executable header, the host I/O shims, and the generated
runtime/encoding. Per-target variants instead of a target flag,
because the core has no argument parsing and no honest room to grow
one in hand-encoded form. A variant is the same core with different
hand-encoded pieces spliced in, which keeps the original Linux
compiler byte-identical. Names are `zandp-<host>-to-<target>`, built
by `tools/make_variants.py` into `dist/`, listings in
`src/generated/listings/`. Hosts: Linux, Windows, macOS on x86-64.
Targets add Linux ARM64 and macOS ARM64. 15 variants, 5,038 to 8,287
bytes each.

Per target:

- **Linux x86-64** is the original. The variant produced by the
  generator passes the same 31/31 suite; `./zandp` itself is
  untouched and still 4,886 bytes.
- **Windows x86-64** is a PE32+ console executable, image base
  `0x400000`, no ASLR (the code uses absolute addresses), one RWX
  `.text` section whose zero-filled tail holds the buffers and
  globals at the same addresses as Linux. The import table sits at
  the start of the section and imports `GetStdHandle`, `ReadFile`,
  `WriteFile`, and `ExitProcess` from kernel32. A failed `ReadFile`
  is treated as end of input, which covers the broken-pipe case
  when source is piped in. Host and generated programs ran the full
  suite under Wine 9.0. Real Windows has not run them yet.
- **macOS x86-64** is a static Mach-O with no dyld: `LC_UNIXTHREAD`
  entry, flags 0 (no PIE), `__TEXT` r-x and `__DATA` rw- as separate
  segments, BSD syscall numbers (`0x2000001/3/4`) with carry-flag
  error checks in the host shims. Generated files are padded to at
  least 4,096 bytes because XNU is reported to refuse smaller
  Mach-O files. Structurally checked with `llvm-otool`; not run on
  a Mac. Unverified.
- **Linux ARM64** is an AArch64 ELF, same layout as x86-64 with
  `p_align` `0x10000` so 64K-page kernels load it. The backend is
  new: hand-encoded ARM64 templates plus x86-64 emit helpers that
  write ARM64 instruction words for branches, calls, frame access,
  global access, comparisons (`cset`), and 64-bit constants
  (`movz`/`movk`). The full v0 language compiles, and all 25 test
  programs produced the expected output under qemu-aarch64.
  Physical ARM hardware has not run them yet.
- **macOS ARM64** is an ARM64 Mach-O with `LC_MAIN`, dyld and
  libSystem load commands, `svc #0x80` with the syscall number in
  `x16`, and PC-relative global access (`adrp`) because the image
  slides. It does not emit a code signature, and unsigned ARM64
  code is killed by macOS, so generated programs need
  `codesign --force --sign -` before they run. Emitting an ad-hoc
  signature from the compiler would mean implementing SHA-256 page
  hashing in hand-written machine code; we have not done that.
  Structurally checked only. Unverified.

What's missing, and why:

- **No native ARM64 host compiler.** The ARM64 backend emits ARM64
  code from an x86-64 host. A compiler that itself runs on ARM64
  means rewriting the whole core in hand-encoded AArch64. That is
  the honest next step, and qemu-aarch64 now exists in our test
  setup to check it against, but it is not in 0.2.0 and we do not
  claim it.
- **No Android or iOS.** Android wants PIE executables linked
  against its own loader conventions and iOS wants signed app
  bundles with entitlements. Neither is a header swap, and faking
  either would be worse than leaving them out.

## 0.3.0 control flow (development branch, not released)

The core grew from 4,886 bytes (0.2.0) to 7,793 bytes on the
development branch: `else if`, `and`/`or`/`not` with short-circuit
jumps, `True`/`False`, `break`/`continue`, `for` over `range`,
augmented assignment, and error line numbers. Same rules as
everything above — every new byte hand-encoded in the core listing
or the ARM64 template fragment, mechanical aids limited to the
label resolver and the variant splicer.

Two design points worth writing down. Loop contexts live in a bump
pool in the compiler's zero-filled tail: each loop being parsed
pushes a context with its break/continue patch lists, which is how
`break` finds the innermost loop and how using it outside a loop
is a compile error. And a `for` loop keeps its counter, stop, and
step on the generated program's stack, so nested and recursive
loops each get their own; `break` pops those three slots on the
way out. Error line numbers are counted at error time from the
source position, newlines before the cursor plus one, which lands
on the offending line for the parse errors we have tests for.

Verification on the branch: 67/67 tests native (38 language, 29
error with exact line numbers), compile/error 67/67 on all five
targets, programs 38/38 on Linux native, ARM64 under
qemu-aarch64, and Windows under Wine, including the Windows host
compiler itself. macOS is compile-checked only. Not released yet.

## Next step

Stage-0 exists to bootstrap. Once ZandP reads/writes files and
handles byte arrays, we rewrite the compiler in ZandP and compile it
with stage-0. From there it's self-hosting, and stage-0 stays around
as the historical seed.
