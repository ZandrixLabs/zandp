---
title: Installation
---

# Installation

There is nothing to install, really. ZandP is one small executable, and
the programs it compiles are standalone. You need Linux on x86-64.

## Download the compiler

Grab `zandp-linux-x86_64` from the
[latest release](https://github.com/ZandrixLabs/zandp/releases), make it
executable, and you're done:

```bash
chmod +x zandp-linux-x86_64
mv zandp-linux-x86_64 zandp
./zandp < hello.zp > hello
chmod +x hello
./hello
```

## Build it yourself

If you'd rather not trust a downloaded binary — fair enough, that's
rather the point of this project — you can rebuild the compiler from its
source. The source is the hand-encoded listing in
`src/stage0-listing.txt`, and `src/stage0.hex` has the same bytes as
plain hex, so rebuilding is only a hex-to-binary transcription:

```bash
git clone https://github.com/ZandrixLabs/zandp.git
cd zandp
perl -ne 's/[^0-9a-fA-F]//g; print pack("H*", $_)' src/stage0.hex > zandp
chmod +x zandp
```

The result should be 4,886 bytes, identical to the release binary. How
the compiler works, including exactly what mechanical help was used to
resolve label offsets in the listing, is documented in
[Compiler internals](stage0-internals.md).

## Check it works

```bash
echo 'print("Hello from ZandP")' > hello.zp
./zandp < hello.zp > hello
chmod +x hello
./hello
```

That should print `Hello from ZandP`. You can also run the test suite
from the repository:

```bash
tests/run_tests.sh ./zandp
```

31 tests, all passing at release.
