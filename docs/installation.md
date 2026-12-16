---
title: Installation
---

# Installation

Nothing to install, really. One small executable, and the programs it
compiles stand on their own. Since 0.2.0 there's a compiler variant
for each host/target pair, named `zandp-<host>-to-<target>` — pick
the file for the machine you compile on and the one the program
should run on. Hosts are Linux, Windows, and macOS on x86-64.
Targets add Linux ARM64 and macOS ARM64. No native ARM64 host
compiler yet, so ARM64 programs get cross-compiled from x86-64.

## Linux x86-64

Grab `zandp-linux-x86_64-to-linux-x86_64` from the
[latest release](https://github.com/ZandrixLabs/zandp/releases):

```bash
chmod +x zandp-linux-x86_64-to-linux-x86_64
mv zandp-linux-x86_64-to-linux-x86_64 zandp
./zandp < hello.zp > hello
chmod +x hello
./hello
```

For another system, use the variant with that target in the name.
`zandp-linux-x86_64-to-windows-x86_64` writes a Windows `.exe`,
`zandp-linux-x86_64-to-linux-arm64` writes an ARM64 Linux executable.
Same usage either way; only the output format changes.

## Windows x86-64

Download `zandp-windows-x86_64-to-windows-x86_64.exe` and run it from
a command prompt or PowerShell:

```bat
zandp-windows-x86_64-to-windows-x86_64.exe < hello.zp > hello.exe
hello.exe
```

Generated programs are console executables importing only kernel32
(`GetStdHandle`, `ReadFile`, `WriteFile`, `ExitProcess`). We ran the
Windows host and target under Wine 9.0, full suite included. That's
not a run on real Windows — still on our list — so read this as
tested under Wine, not proven.

## macOS x86-64

Download `zandp-macos-x86_64-to-macos-x86_64`, make it executable,
and compile the same way:

```bash
chmod +x zandp-macos-x86_64-to-macos-x86_64
./zandp-macos-x86_64-to-macos-x86_64 < hello.zp > hello
chmod +x hello
./hello
```

Straight talk on this one: the macOS variants haven't run on a Mac
yet. We checked Mach-O structure and disassembly with LLVM tools,
and the design avoids dyld on x86-64 (`LC_UNIXTHREAD` entry, direct
BSD syscalls), but nobody has watched one start. Try it and tell us
how it went — we'd genuinely like to know. A downloaded copy may
also get quarantined by Gatekeeper. That's macOS policy for unsigned
downloads, not something the compiler can fix from inside.

## macOS ARM64 (Apple Silicon)

Cross-compile from an x86-64 host with
`zandp-<host>-to-macos-arm64`, then sign the result. Unsigned ARM64
code gets killed by macOS before it starts, so this step isn't
optional:

```bash
./zandp-linux-x86_64-to-macos-arm64 < hello.zp > hello
chmod +x hello
codesign --force --sign - ./hello
./hello
```

The compiler doesn't emit a signature itself yet. Doing that means
SHA-256 page hashing inside the hand-written compiler, which we
haven't built. And like macOS x86-64, this target is structurally
checked only — unverified on real hardware.

## Linux ARM64

Cross-compile from an x86-64 host:

```bash
./zandp-linux-x86_64-to-linux-arm64 < hello.zp > hello
chmod +x hello
```

Copy `hello` to the ARM64 machine and run it there. All 25 test
programs produced the expected output under qemu-aarch64. A run on
physical ARM hardware is still outstanding.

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
The other variants come from the same listing plus the hand-encoded
fragments in `src/fragments/`:

```bash
python3 tools/make_variants.py
```

That writes 15 variant binaries to `dist/` and their listings to
`src/generated/listings/`. The script splices hand-encoded fragments
and relocates address constants. It doesn't encode instructions.
[Compiler internals](stage0-internals.md) documents how, including
exactly what mechanical help was used.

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
tests/run_cross_tests.sh
```

31 tests in the first suite, all passing. The second compiles every
test program for all five targets and runs whichever ones your
machine has a runner for.
