#!/usr/bin/env python3
"""Resolve label references in the hand-encoded stage-0 listing.

Transparency note: every instruction byte in src/stage0-listing.txt was
encoded by hand. This script does not encode instructions. It only
computes label offsets/displacements/addresses (the @tokens), checks
that short jumps fit in a signed byte, concatenates the hex, and
writes src/stage0.hex. Building the compiler from stage0.hex needs
nothing but a hex-to-binary transcription (see README).
"""
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LISTING = ROOT / "src" / "stage0-listing.txt"
OUT_HEX = ROOT / "src" / "stage0.hex"
BASE = 0x400000
GEN_RUNTIME = 0x400078

TOKEN_SIZES = {"rel32": 4, "rel8": 1, "addr64": 8, "genaddr64": 8,
               "len32": 4, "filesz64": 8}


def parse():
    labels = {}
    items = []  # (offset, token_text)
    offset = 0
    started = False
    for lineno, raw in enumerate(LISTING.read_text().splitlines(), 1):
        if not started:
            if 'ELF64 header' in raw:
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
    return labels, items, offset


def main():
    labels, items, total = parse()
    data = bytearray(total)
    for offset, tok in items:
        if not tok.startswith("@"):
            data[offset] = int(tok, 16)
            continue
        body = tok[1:]
        kind, _, arg = body.partition(":")
        if kind == "filesz64":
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
            data[offset:offset + 8] = struct.pack("<Q", BASE + labels[arg])
        elif kind == "genaddr64":
            addr = GEN_RUNTIME + (labels[arg] - labels["runtime_template"])
            data[offset:offset + 8] = struct.pack("<Q", addr)
    hex_text = data.hex()
    lines = [hex_text[i:i + 64] for i in range(0, len(hex_text), 64)]
    OUT_HEX.write_text("\n".join(lines) + "\n")
    print(f"stage0: {total} bytes, {len(labels)} labels -> {OUT_HEX}")


if __name__ == "__main__":
    sys.exit(main())
