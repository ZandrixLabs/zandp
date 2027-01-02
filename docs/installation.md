---
title: Installation
---

# Installation

Nothing to install, really. One small executable, and the programs it
compiles stand on their own.

There are six native compiler variants — Linux, Windows, and macOS,
each on x86-64 and ARM64 — named `zandp-<os>-<arch>`. Pick the one
matching your computer. It runs there and builds programs for that
same system. 0.5.0 is the latest release; the six-variant
layout shipped in 0.3.0. zandp-macos-arm64 is included but unverified: it has not run on macOS ARM64 hardware or CI (the macos-14 runner was retired before it started). zandp-macos-x86_64 and zandp-windows-arm64.exe are structural checks only, not run. Linux x86-64, Linux ARM64 and Windows x86-64 passed 153/153.

| Variant | System |
| --- | --- |
| `zandp-linux-x86_64` | Linux, x86-64 |
| `zandp-windows-x86_64.exe` | Windows, x86-64 |
| `zandp-macos-x86_64` | macOS, Intel |
| `zandp-linux-arm64` | Linux, ARM64 |
| `zandp-windows-arm64.exe` | Windows, ARM64 |
| `zandp-macos-arm64` | macOS, Apple Silicon |

## Linux (x86-64 or ARM64)

Grab the variant for your architecture from the
[latest release](https://github.com/ZandrixLabs/zandp/releases):

```bash
chmod +x zandp-linux-x86_64
mv zandp-linux-x86_64 zandp
./zandp < hello.zp > hello
chmod +x hello
./hello
```

Linux x86-64 is native-tested with the full suite. Linux ARM64 ran
the full suite under qemu-aarch64, compiler and generated programs
both. A run on physical ARM hardware is still outstanding — qemu
isn't hardware, and we say so wherever it comes up.

## Windows (x86-64 or ARM64)

Download the variant for your architecture and run it from a command
prompt or PowerShell:

```bat
zandp-windows-x86_64.exe < hello.zp > hello.exe
hello.exe
```

Generated programs are console executables importing only kernel32
(`GetStdHandle`, `ReadFile`, `WriteFile`, `ExitProcess`). The x86-64
variant ran the full suite under Wine 9.0. Windows ARM64 is new: it
ran the full suite through a qemu PE harness with kernel32 stubbed
by Linux syscalls, which exercises the compiler and generated
programs but is not real Windows — Wine on x86-64 cannot run ARM64
PE files at all. Both still want a run on real Windows.

## macOS (Intel or Apple Silicon)

Download the variant for your architecture, make it executable, and
compile the same way:

```bash
chmod +x zandp-macos-arm64
./zandp-macos-arm64 < hello.zp > hello
chmod +x hello
codesign --force --sign - ./hello
./hello
```

The `codesign` step is Apple Silicon only, and it isn't optional:
unsigned ARM64 code gets killed by macOS before it starts. The
compiler doesn't emit a signature itself yet — that means SHA-256
page hashing inside the compiler, which we haven't built. The
compiler binary itself needs the same treatment if macOS refuses
to start it.

Straight talk on macOS generally: neither variant has run on a Mac
yet. We checked Mach-O structure and disassembly with LLVM tools,
and compile-checked the full suite for both architectures, but
nobody has watched one start. Try it and tell us how it went — we'd
genuinely like to know. A downloaded copy may also get quarantined
by Gatekeeper. That's macOS policy for unsigned downloads, not
something the compiler can fix from inside.

## Build it yourself

Don't trust a downloaded binary? Fair enough — that's rather the
point of the project. Rebuild from source. The original Linux
compiler's source is the hand-encoded listing in
`src/core/stage0-listing.txt`, and `src/core/stage0.hex` holds the same bytes
as plain hex, so that one is just a hex-to-binary transcription:

```bash
git clone https://github.com/ZandrixLabs/zandp.git
cd zandp
perl -ne 's/[^0-9a-fA-F]//g; print pack("H*", $_)' src/core/stage0.hex > zandp
chmod +x zandp
```

You should get 4,886 bytes, identical to the 0.1.0 release binary.
The six variants come from the same listing plus the hand-encoded
fragments in `src/fragments/`:

```bash
python3 tools/make_variants.py
```

That writes the six variant binaries to `dist/` and their listings
to `src/generated/listings/`. For x86-64 the script splices
hand-encoded fragments and relocates address constants. For ARM64
it also translates the hand-encoded x86-64 core instruction by
instruction (`tools/arm64_host.py`) — a mechanical aid we disclose
rather than hide. [Compiler internals](stage0-internals.md)
documents exactly what help was used where.

## Check it works

```bash
echo 'print("Hello from ZandP")' > hello.zp
./zandp < hello.zp > hello
chmod +x hello
./hello
```

Should print `Hello from ZandP`. The test suites, from the repo:

```bash
tests/run_tests.sh ./zandp
tests/run_variants_tests.sh
```

203 tests in the first suite (75 language, 65 compile-error,
58 runtime-error, and 5 command-line checks) on the development
branch, all passing on Linux x86-64. The example programs have their own check —
each one compiles, runs, and must print exactly the output in
its `.expected` file beside it:

```bash
tests/run_examples.sh ./zandp
```
The second runs the same suite through each variant your machine
has a runner for — Linux natively, Linux ARM64 under qemu-aarch64,
Windows x86-64 under Wine — and checks the rest structurally.
