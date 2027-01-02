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

Same rule for the variants below, with one addition stated plainly
further down. The per-OS pieces — PE and Mach-O headers, host I/O
shims, runtimes, macOS syscall numbers, ARM64 templates, the x86-64
emit helpers that produce ARM64 words — were hand-encoded in
`src/fragments/`. Mechanical aids, same kind as the label resolver:

- `tools/make_variants.py` splices the hand-encoded fragments into
  the shared parser/codegen core, relocates absolute address
  constants for a different load base, rewrites absolute disp32
  scalar accesses to RIP-relative form (disp32 cannot reach
  `0x100000000`), rewrites imm32 address add/sub into an imm64
  sequence, patches template-length immediates, and for ARM64
  swaps x86 emit sequences for calls to the hand-encoded emit
  helpers.
- `tools/arm64_host.py` is the addition. An ARM64 compiler cannot
  run the x86-64 core bytes, so for the three ARM64 variants this
  script translates the hand-encoded core listing instruction by
  instruction into ARM64: a fixed register map (rax=x19, rbx=x20,
  rcx=x21, rdx=x22, rsi=x23, rdi=x24, r8=x25, r12=x26, and a
  virtual stack pointer in x28 so the real sp stays 16-byte
  aligned), flag-setting arithmetic where x86 sets flags, and the
  return address saved on the virtual stack around every call,
  mirroring the x86 call push. That is a mechanical translation of
  hand-encoded source, not a hand-encoded ARM64 core, and we label
  it that way. The generated ARM64 listing is checked in under
  `src/generated/listings/` so every word can be inspected. No C,
  assembler, or compiler is involved at any point.
- Verification used `file`, `llvm-readobj`/`llvm-otool`/
  `llvm-objdump` disassembly and structure checks, Wine 9.0 for
  Windows x86-64, qemu-aarch64 for Linux ARM64, and a qemu PE
  harness with kernel32 stubbed by Linux syscalls for Windows
  ARM64. Those tools only inspected or ran the bytes.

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
too. On Linux x86-64, generated-program globals are at
`0x440000`, hence a 258,048-byte (0x3f000) program cap; the
other variants keep globals at `0x410000` and the 61,440-byte
cap through transforms in `tools/make_variants.py`. Code
mustn't reach the variable area either way. The Linux move
exists so the stage-1 compiler written in ZandP (100,809
bytes compiled by stage-0) fits in a generated program.

## Limits that come from this design

Caps: 256 globals, 64 functions, 15 parameters and 15 locals per
function (parameters not counted in the locals). Names max 15
characters, because symbol entries store 16-byte zero-padded names.
Source max 256 KiB. One pass, no optimization — generated code is
correct, not clever.

## Operating-system variants

Six native variants, named `zandp-<os>-<arch>`: Linux, Windows, and
macOS, each on x86-64 and ARM64. Each compiler runs on that system
and builds programs for that same system — pick the file matching
your computer, no host/target matrix to decode. Built by
`tools/make_variants.py` into `dist/`, listings in
`src/generated/listings/`. On the development branch they are
12,085 to 25,442 bytes. The cross-compilation templates remain in the
compiler internals; bringing cross-compiling back as a `--target`
flag is a post-self-hosting item.

One shared parser/codegen core. What varies is the executable
header, the host I/O shim, and the generated runtime/encoding. The
x86-64 variants splice hand-encoded fragments into the core. The
ARM64 variants translate the core with `tools/arm64_host.py` (see
the transparency note) and splice in hand-encoded ARM64 shims,
headers, templates, and runtimes.

Per variant:

- **Linux x86-64** is the original. `./zandp` itself is untouched
  and still 4,886 bytes; the development-branch variant is 12,085
  bytes after the 0.3.0 control flow and the 0.4.0 text, list,
  dictionary, and input increments. Full suite native: 139/139
  (63 language, 42 error, 34 runtime-error).
- **Windows x86-64** is a PE32+ console executable, image base
  `0x400000`, no ASLR (the code uses absolute addresses), one RWX
  `.text` section whose zero-filled tail holds the buffers and
  globals at the same addresses as Linux. The import table sits at
  the start of the section and imports `GetStdHandle`, `ReadFile`,
  `WriteFile`, and `ExitProcess` from kernel32. A failed `ReadFile`
  is treated as end of input, which covers the broken-pipe case
  when source is piped in. Compiler and generated programs ran the
  full suite under Wine 9.0. Real Windows has not run them yet.
- **macOS x86-64** is a static Mach-O with no dyld: `LC_UNIXTHREAD`
  entry, flags 0 (no PIE), `__TEXT` r-x and `__DATA` rw- as separate
  segments, BSD syscall numbers (`0x2000001/3/4`) with carry-flag
  error checks in the host shims. Generated files are padded to at
  least 4,096 bytes because XNU is reported to refuse smaller
  Mach-O files. Structurally checked with `llvm-otool`;
  compile-checked for the full suite; not run on a Mac. Unverified.
- **Linux ARM64** is an AArch64 ELF, same layout as x86-64 with
  `p_align` `0x10000` so 64K-page kernels load it. The backend is
  hand-encoded ARM64 templates plus emit helpers that write ARM64
  instruction words for branches, calls, frame access, global
  access, comparisons (`cset`), and 64-bit constants
  (`movz`/`movk`). The compiler itself is the translated core with
  a hand-encoded Linux ARM64 host shim. Full suite under
  qemu-aarch64, compiler and generated programs: 38/38 and 29/29.
  Physical ARM hardware has not run them yet.
- **Windows ARM64** is new: a PE32+ ARM64 console executable
  (machine `0xaa64`), same image layout and kernel32 imports as
  x86-64, AAPCS64 calling convention — arguments in x0-x4, no
  shadow space, sp 16-byte aligned. The runtime calls kernel32 the
  same way. Wine on x86-64 cannot run ARM64 PE files, so
  verification was a qemu harness that maps the PE image, stubs
  the four kernel32 imports with Linux syscalls, and jumps to the
  entry point: compiler and generated programs passed 38/38 and
  29/29 that way. That exercises our bytes, not the Windows
  loader. Real Windows ARM64 has not run them. Unverified there.
- **macOS ARM64** is an ARM64 Mach-O with `LC_MAIN`, dyld and
  libSystem load commands, `svc #0x80` with the syscall number in
  `x16`, and PC-relative global access (`adrp`) because the image
  slides. The compiler's own `__DATA` segment is widened to hold
  its buffers. It does not emit a code signature, and unsigned
  ARM64 code is killed by macOS, so the compiler and generated
  programs need `codesign --force --sign -` before they run.
  Emitting an ad-hoc signature from the compiler would mean
  implementing SHA-256 page hashing in the compiler; we have not
  done that. Structurally checked and compile-checked only.
  Unverified on a Mac.

What's missing, and why:

- **No Android or iOS.** Android wants PIE executables linked
  against its own loader conventions and iOS wants signed app
  bundles with entitlements. Neither is a header swap, and faking
  either would be worse than leaving them out.
- **No 32-bit.** 64-bit only, x86-64 and ARM64, by decision.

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
error with exact line numbers). Across the six native variants:
38/38 compile+run and 29/29 error on Linux x86-64 native, Linux
ARM64 under qemu-aarch64, and Windows x86-64 under Wine; Windows
ARM64 the same numbers through the qemu PE harness described
above; macOS x86-64 and ARM64 compile-checked and structurally
inspected only. Not released yet.

## 0.4.0 text, lists, and dictionaries (development branch, not released)

Values are a tag-and-word pair now: tag 0 integer, 1 text, 2 list,
3 dictionary. Text objects are a length followed by bytes. A list
is a 24-byte header — length, capacity, element-array pointer —
over a separate array of 64-bit integers that doubles when it
fills. A dictionary reuses that header shape over an array of
32-byte entries: key text pointer, value tag, value word, and a
reserved word. Lookup is a linear scan comparing keys by content;
insertion order is entry order, overwriting keeps the entry's
position, and growth doubles the entry array from capacity 4.
`for k in d` copies the key pointers into a snapshot array before
the loop starts, which is what makes adding keys in the body safe
and invisible to the iteration. All of it lives in a bump
arena in the generated program: 256 MiB of virtual address
space on Linux x86-64, 16 MiB on the other variants. There
is no garbage collector, and running out is a runtime
error. Updating the header in place on
growth is what makes aliasing work: every name holding the list or
dictionary points at the same header. Equality is by value for
integers, by content for text, and by identity for lists and
dictionaries; ordering only works for integer/integer and
text/text, everything else is a runtime type error.

Verification for the lists increment was 94/94 native on Linux
x86-64 and 94/94 under qemu-aarch64 for Linux ARM64, compiler and
generated programs. The ARM64 run is what caught the text
increment's leftovers — runtime messages not padded to a 4-byte
boundary (compiled code started misaligned and died with an
illegal instruction), an allocator align shift encoded as a
bitfield extract, text printing taking its newline address from
the zero register, and a stale division-by-zero message address.

Verification for the dictionaries increment: 116/116 on Linux
x86-64 native, 116/116 on Linux ARM64 under qemu-aarch64, and
116/116 on Windows x86-64 under Wine, compiler and generated
programs each time. macOS x86-64, macOS ARM64, and Windows ARM64
are structural checks only, not run. Three bugs came out of it.
The `for` condition template left the previous value's tag in the
tag register, so printing text in a loop crashed the next
condition test; it now resets the tag to integer. The ARM64
container-pair pop template popped 24 bytes instead of 16, so
index assignment inside a loop shifted the stack and corrupted
the loop slots. And the PE header's `SizeOfImage` (0x101000)
didn't cover the section `VirtualSize` (0x1020000), so Wine
refused the Windows compiler as a bad executable format — that
predated dictionaries and is why the lists increment couldn't run
under Wine. It is 0x1021000 now. The ARM64 runtime message
addresses are label-resolved through a new `@armadr` token in the
resolver — the same kind of displacement computation it already
did for jumps, disclosed here; it still does not encode
instructions.

## 0.4.0 input and int conversion (development branch, not released)

`input()` is a zero-argument builtin; `int(x)` reuses the
one-argument builtin path `len`/`ord`/`pop` already had. The
runtime work is per operating system, in each runtime fragment,
because reading stdin is where the systems differ: a `read`
syscall on Linux, the BSD-numbered one with its carry-flag error
check on macOS, `ReadFile` on the standard input handle through
the kernel32 import table on Windows. All of them read a byte at
a time into an arena buffer that starts at 64 bytes of capacity
and doubles when it fills, copying the line so far. Byte at a
time is slow; it is also the simplest way to never consume past
the newline, which is what makes consecutive `input()` calls read
consecutive lines with no buffered state to keep between calls.
EOF, and a failed read, both end the line: empty text if nothing
was read yet. A trailing CR is stripped, so CRLF and LF input
agree.

`int()` parses in the runtime too. It accumulates the magnitude
as an unsigned value and checks it against 922337203685477580
(the limit divided by ten) before each multiply, with the last
digit capped at 7, or 8 when a minus sign was seen. That is what
lets `-9223372036854775808` parse while
`9223372036854775808` is the invalid-integer runtime error
instead of wrapping. The ARM64 copies of both functions sit
after the runtime message data, so the hand-computed `adr`
offsets in the older error paths did not move; the new error
message is addressed with an `adr` whose offset is the three
instructions in front of it.

Verification for this increment, rebased onto the dictionaries
increment: 139/139 native on Linux x86-64, 139/139 under
qemu-aarch64 for Linux ARM64, and 139/139 under Wine for Windows
x86-64, compiler and generated programs. Before dictionaries
landed, the Windows run was 113/115: `for_range` and
`for_in_function` crashed printing inside a `for` loop, a
pre-existing bug the dictionaries increment fixed. The Wine run
also needed the PE `SizeOfImage` corrected first (it did not
cover the section `VirtualSize`, and Wine rejected the
executables); both PE headers carry the fix. The new ARM64 and
x86-64 runtime blocks were also checked by disassembly
(llvm-objdump/objdump, inspection only), which caught two
encoding mistakes before the suite did. macOS x86-64, macOS
ARM64, and Windows ARM64 are built and structurally checked
only, not run.

## Next step

Stage-0 exists to bootstrap. Once ZandP reads/writes files and
handles byte arrays, we rewrite the compiler in ZandP and compile it
with stage-0. From there it's self-hosting, and stage-0 stays around
as the historical seed.
