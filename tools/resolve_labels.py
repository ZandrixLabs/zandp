#!/usr/bin/env python3
"""Resolve label references in the hand-encoded stage-0 listings.

Transparency note: every instruction byte in the listings was encoded by
hand. This script does not encode instructions. It only computes label
offsets/displacements/addresses (the @tokens), checks that short jumps
fit in a signed byte, concatenates the hex, and writes the .hex file.
Building a compiler from its .hex needs nothing but a hex-to-binary
transcription (see README).

With no arguments it rebuilds the original Linux x86-64 compiler hex
(src/core/stage0.hex) exactly as before. Variant listings (other hosts and
targets, see tools/make_variants.py) pass --listing/--out/--base/
--gen-runtime.
"""
import argparse
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TOKEN_SIZES = {"rel32": 4, "rel8": 1, "addr64": 8, "genaddr64": 8,
               "len32": 4, "filesz64": 8, "rip32": 4, "addr64off": 8,
               "filesz32": 4, "rawsize32": 4, "fileszminus64": 8,
               "armb": 4, "armbl": 4, "armbc": 4, "armadr": 4, "armadrp": 4,
               "armaddlo": 4}


def parse(listing_path):
    labels = {}
    items = []  # (offset, token_text)
    offset = 0
    started = False
    for lineno, raw in enumerate(listing_path.read_text().splitlines(), 1):
        if not started:
            if 'ELF64 header' in raw or '---- header' in raw:
                started = True
            continue
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*):", line)
        if m:
            name = m.group(1)
            if name in labels:
                raise SystemExit(f"duplicate label {name} line {lineno}")
            labels[name] = offset
            continue
        for tok in line.split():
            if re.fullmatch(r"[0-9a-f]{2}", tok):
                items.append((offset, tok))
                offset += 1
            elif tok.startswith("@"):
                kind = tok[1:].split(":", 1)[0]
                if kind not in TOKEN_SIZES:
                    raise SystemExit(f"bad token {tok} line {lineno}")
                items.append((offset, tok))
                offset += TOKEN_SIZES[kind]
            else:
                raise SystemExit(f"unparsable token {tok!r} line {lineno}")
    if not started:
        raise SystemExit(f"no header marker found in {listing_path}")
    return labels, items, offset


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listing", default=str(ROOT / "src" / "core" / "stage0-listing.txt"))
    ap.add_argument("--out", default=str(ROOT / "src" / "core" / "stage0.hex"))
    ap.add_argument("--base", default="0x400000",
                    help="load address of this compiler image")
    ap.add_argument("--va-delta", default="0",
                    help="added to label addresses (PE: code RVA 0x1000 "
                         "at file offset 0x400, so 0xc00)")
    ap.add_argument("--gen-runtime", default="0x400078",
                    help="address where the runtime template lands in "
                         "generated programs")
    args = ap.parse_args()
    base = int(args.base, 0)
    va_delta = int(args.va_delta, 0)
    gen_runtime = int(args.gen_runtime, 0)
    listing_path = Path(args.listing)
    out_hex = Path(args.out)

    labels, items, total = parse(listing_path)
    data = bytearray(total)
    for offset, tok in items:
        if not tok.startswith("@"):
            data[offset] = int(tok, 16)
            continue
        body = tok[1:]
        kind, _, arg = body.partition(":")
        if kind == "filesz32":
            data[offset:offset + 4] = struct.pack("<I", total)
        elif kind == "rawsize32":
            # PE section raw size: file bytes after the 0x400 header,
            # rounded up to the 0x200 file alignment.
            raw = total - 0x400
            raw = (raw + 0x1FF) & ~0x1FF
            data[offset:offset + 4] = struct.pack("<I", raw)
        elif kind == "fileszminus64":
            data[offset:offset + 8] = struct.pack("<Q", total - int(arg, 0))
        elif kind == "filesz64":
            data[offset:offset + 8] = struct.pack("<Q", total)
        elif kind == "len32":
            a, b = arg.split(",")
            data[offset:offset + 4] = struct.pack(
                "<I", labels[b] - labels[a])
        elif kind == "rel32":
            disp = labels[arg] - (offset + 4)
            data[offset:offset + 4] = struct.pack("<i", disp)
        elif kind == "rel8":
            disp = labels[arg] - (offset + 1)
            if not -128 <= disp <= 127:
                raise SystemExit(
                    f"rel8 to {arg} out of range: {disp} at offset {offset}")
            data[offset] = disp & 0xFF
        elif kind == "addr64":
            data[offset:offset + 8] = struct.pack("<Q", base + va_delta + labels[arg])
        elif kind == "addr64off":
            # Absolute address of a fixed offset in this image (buffers).
            data[offset:offset + 8] = struct.pack(
                "<Q", base + int(arg, 0))
        elif kind == "rip32":
            # RIP-relative displacement to a fixed offset in this image
            # (scalar variables in the zero-filled tail).
            disp = int(arg, 0) - (offset + 4)
            data[offset:offset + 4] = struct.pack("<i", disp)
        elif kind in ("armb", "armbl", "armbc", "armadr",
                          "armadrp", "armaddlo"):
            # ARM64 host words (see tools/arm64_host.py): branch offsets
            # are in instruction units from this word.
            if kind == "armbc":
                cond, _, label = arg.partition(":")
                disp = (labels[label] - offset) // 4
                word = 0x54000000 | (disp & 0x7FFFF) << 5 | int(cond)
            elif kind == "armadr":
                reg, _, label = arg.partition(":")
                disp = labels[label] - offset
                if not -(1 << 20) <= disp < (1 << 20):
                    raise SystemExit(f"armadr to {label} out of range: {disp}")
                word = 0x10000000 | (disp & 3) << 29 | \
                    ((disp >> 2) & 0x7FFFF) << 5 | int(reg)
            elif kind in ("armadrp", "armaddlo"):
                reg, _, label = arg.partition(":")
                addr = base + va_delta + labels[label]
                if kind == "armadrp":
                    pc = base + va_delta + offset
                    pages = (addr >> 12) - (pc >> 12)
                    word = 0x90000000 | (pages & 3) << 29 | \
                        ((pages >> 2) & 0x7FFFF) << 5 | int(reg)
                else:
                    word = 0x91000000 | (addr & 0xFFF) << 10 | \
                        int(reg) << 5 | int(reg)
            else:
                disp = (labels[arg] - offset) // 4
                word = (0x14000000 if kind == "armb" else 0x94000000) | \
                    (disp & 0x3FFFFFF)
            data[offset:offset + 4] = struct.pack("<I", word)
        elif kind == "genaddr64":
            addr = gen_runtime + (labels[arg] - labels["runtime_template"])
            data[offset:offset + 8] = struct.pack("<Q", addr)
    hex_text = data.hex()
    lines = [hex_text[i:i + 64] for i in range(0, len(hex_text), 64)]
    out_hex.write_text("\n".join(lines) + "\n")
    print(f"{listing_path.name}: {total} bytes, {len(labels)} labels -> {out_hex}")


if __name__ == "__main__":
    sys.exit(main())
