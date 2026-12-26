#!/usr/bin/env python3
"""Build the six native ZandP compiler variants.

Transparency note, same rule as the original stage-0: no C, assembler,
or compiler encodes any instruction here. Every instruction byte comes
from a hand-encoded listing: the shared parser/codegen core in
src/core/stage0-listing.txt, plus hand-encoded per-OS fragments in
src/fragments/ (headers, host I/O shims, generated-program runtimes,
ARM64 templates and emit helpers).

This script only does mechanical assembly of those listings:
  - splices fragments in place of the Linux-specific regions,
  - relocates absolute address constants for a different load base
    (the same kind of arithmetic tools/resolve_labels.py does for
    label displacements),
  - rewrites absolute disp32 scalar accesses to RIP-relative form
    (needed when the load base is 0x100000000, where disp32 cannot
    reach), and imm32 address add/sub to an imm64 sequence,
  - patches template-length immediates when a target's template has
    a different length,
  - for ARM64 targets, swaps the x86 emit sequences for calls to
    hand-encoded emit helpers that emit ARM64 instruction words.

Shipped variants are native only, one per operating system and
architecture: zandp-<os>-<arch> for Linux, Windows, and macOS on
x86-64 and ARM64. Each runs on that system and builds programs for
that same system. The cross-compilation templates remain in the
compiler internals; a --target flag is a post-self-hosting item.

The x86-64 variants splice the hand-encoded core as before. The
ARM64 variants translate that core instruction by instruction with
tools/arm64_host.py (a disclosed mechanical aid) and splice in the
hand-encoded ARM64 host shims, headers, templates, and runtimes.

It writes variant listings to src/generated/listings/ + src/generated/hex/ and, by running
the resolver and a hex-to-binary transcription, compiler binaries to
dist/. The original Linux x86-64 compiler (src/core/stage0-listing.txt,
./zandp) is not touched.
"""
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
FRAGMENTS = SRC / "fragments"
LISTINGS = SRC / "generated" / "listings"
HEX = SRC / "generated" / "hex"
DIST = ROOT / "dist"

# ---------------------------------------------------------------- hosts
# base: load address. va_delta: code label VA = base + va_delta + file
# offset (PE only). header: fragment file. header_len: bytes.
HOSTS = {
    "linux-x86_64": dict(base=0x400000, va_delta=0,
                         header="header-elf-x86_64.txt", header_len=120),
    "windows-x86_64": dict(base=0x400000, va_delta=0xC00,
                           header="header-pe-x86_64.txt", header_len=1536),
    "macos-x86_64": dict(base=0x100000000, va_delta=0,
                         header="header-macho-x86_64.txt", header_len=456),
}

# -------------------------------------------------------------- targets
# code_delta: generated code VA = base + code_delta + file offset.
# globals: absolute address of global variable 0 (None for macOS ARM64,
# where access is PC-relative because the image slides).
TARGETS = {
    "linux-x86_64": dict(base=0x400000, code_delta=0, arch="x86",
                         header="header-elf-x86_64.txt", header_len=120,
                         runtime=None, globals=0x410000),
    "windows-x86_64": dict(base=0x400000, code_delta=0xC00, arch="x86",
                           header="header-pe-x86_64.txt", header_len=1536,
                           runtime="runtime-windows-x86_64.txt",
                           globals=0x410000),
    "macos-x86_64": dict(base=0x100000000, code_delta=0, arch="x86",
                         header="header-macho-x86_64.txt", header_len=456,
                         runtime="runtime-macos-x86_64.txt",
                         globals=0x100010000),
    "linux-arm64": dict(base=0x400000, code_delta=0, arch="arm64",
                        header="header-elf-arm64.txt", header_len=120,
                        runtime="runtime-linux-arm64.txt",
                        globals=0x410000),
    "macos-arm64": dict(base=0x100000000, code_delta=0, arch="arm64",
                        header="header-macho-arm64.txt", header_len=464,
                        runtime="runtime-macos-arm64.txt",
                        globals=None),
    "windows-arm64": dict(base=0x400000, code_delta=0xC00, arch="arm64",
                          header="header-pe-arm64.txt", header_len=1536,
                          runtime="runtime-windows-arm64.txt",
                          globals=0x410000),
}

# The six shipped native variants, in download order.
VARIANTS = ["linux-x86_64", "windows-x86_64", "macos-x86_64",
            "linux-arm64", "windows-arm64", "macos-arm64"]

# Template lengths per arch (bytes), for patching mov ecx,N immediates.
TPL_LEN_X86 = dict(tpl_exit=None, tpl_prologue=11, tpl_epilogue=5,
                   tpl_ret0=10, tpl_test_rax=15, tpl_movrcx_pop=9,
                   tpl_cmp_rax_rcx=3, tpl_movzx=4, tpl_add=3, tpl_sub=3,
                   tpl_imul=4, tpl_neg=3, tpl_mov_rax_rdx=3,
                   tpl_div1=5, tpl_div2=5, tpl_normalize=28,
                   tpl_not=28, tpl_mov_rax_0=5, tpl_mov_rax_1=8,
                   tpl_push_pair=3, tpl_pop_rdx_pair=3, tpl_substr_args=12, tpl_tag_int=3, tpl_tag_text=6,
                   tpl_pop_loop=4, tpl_pop_loop4=4, tpl_for_setup1=19,
                   tpl_for_cond=52, tpl_for_load_counter=8,
                   tpl_for_incr=14, tpl_dict_for_setup=7,
                   tpl_dict_for_load_key=20)
TPL_LEN_ARM = dict(tpl_prologue=12, tpl_epilogue=12, tpl_ret0=20,
                   tpl_test_rax=24, tpl_movrcx_pop=12, tpl_cmp_rax_rcx=4,
                   tpl_movzx=4, tpl_add=4, tpl_sub=4, tpl_imul=4,
                   tpl_neg=4, tpl_mov_rax_rdx=4, tpl_div1=12, tpl_div2=4,
                   tpl_normalize=36, tpl_not=36, tpl_mov_rax_0=8,
                   tpl_mov_rax_1=8, tpl_push_pair=4, tpl_pop_rdx_pair=4, tpl_substr_args=16, tpl_tag_int=4,
                   tpl_tag_text=4, tpl_pop_loop=4, tpl_pop_loop4=4,
                   tpl_for_setup1=24,
                   tpl_for_cond=64, tpl_for_load_counter=8,
                   tpl_for_incr=16, tpl_dict_for_setup=24,
                   tpl_dict_for_load_key=16)


def require(condition, message):
    """Fail closed. A bare assert would be stripped by python -O and
    this script would silently ship a wrong compiler variant."""
    if not condition:
        raise SystemExit(f"make_variants: {message}")


def read_fragment(name):
    return (FRAGMENTS / name).read_text().splitlines()


def fragment_section(lines, start_label, end_label=None):
    """Lines from start_label: up to (not including) end_label:."""
    out, on = [], False
    for line in lines:
        if line.strip() == start_label + ":":
            on = True
        elif on and end_label and line.strip() == end_label + ":":
            break
        if on:
            out.append(line)
    if not out:
        raise SystemExit(f"fragment section {start_label} not found")
    return out


def base_regions():
    lines = (SRC / "core" / "stage0-listing.txt").read_text().splitlines()
    def idx(pred, start=0):
        for i in range(start, len(lines)):
            if pred(lines[i]):
                return i
        raise SystemExit("region marker not found")
    i_header = idx(lambda l: "ELF64 header" in l)
    i_start = idx(lambda l: l.strip() == "_start:")
    i_error = idx(lambda l: l.strip() == "error:")
    i_emit1 = idx(lambda l: l.strip() == "emit1:")
    i_tpl = idx(lambda l: l.strip() == "tpl_exit:")
    i_runtime = idx(lambda l: l.strip() == "runtime_template:")
    return dict(
        prose=lines[:i_header],
        header=lines[i_header:i_start],
        main=lines[i_start:i_error],
        error=lines[i_error:i_emit1],
        core=lines[i_emit1:i_tpl],
        templates=lines[i_tpl:i_runtime],
        runtime=lines[i_runtime:],
    )


# ------------------------------------------------------- transformations
ADDR64_RE = re.compile(r"\b([0-9a-f]{2}) ([0-9a-f]{2}) ([0-9a-f]{2}) 00 "
                       r"00 00 00 00\b")


def relocate_imm64(lines, host_base):
    """Rewrite imm64/moffs64 host buffer addresses for a new load base.

    Values in [0x410000, 0x500000) are compiler buffers/tables/scalars
    at fixed offsets from the base. Only the address bytes change.
    """
    out = []
    for line in lines:
        code, sep, comment = line.partition(";")
        def sub(m):
            val = int(m.group(1), 16) | int(m.group(2), 16) << 8 \
                | int(m.group(3), 16) << 16
            if 0x410000 <= val < 0x500000:
                new = host_base + (val - 0x400000)
                return " ".join(f"{b:02x}" for b in struct.pack("<Q", new))
            return m.group(0)
        code = ADDR64_RE.sub(sub, code)
        out.append(code + sep + comment if sep else code)
    return out


SCALAR_RE = re.compile(
    r"^(48 (?:8b 0c|89 0c|3b 1c|3b 0c)) 25 ([0-9a-f]{2}) 40 49 00"
    r"(\s*;.*)?$")
SCALAR_CMP_RE = re.compile(
    r"^(48 83) 3c 25 ([0-9a-f]{2}) 40 49 00 00(\s*;.*)?$")
MODRM_RIP = {"8b 0c": "8b 0d", "89 0c": "89 0d",
             "3b 1c": "3b 1d", "3b 0c": "3b 0d"}


def rip_relative_scalars(lines, va_delta):
    """Absolute disp32 scalar access -> RIP-relative.

    Scalars live at image offset 0x94000+. disp = scalar offset -
    va_delta - (token offset + 4), which the resolver's @rip32 token
    computes from the file offset.
    """
    out = []
    for line in lines:
        m = SCALAR_RE.match(line.strip())
        if m:
            head, off, comment = m.group(1), int(m.group(2), 16), \
                m.group(3) or ""
            modrm = head.split(" ", 1)[1]
            head = "48 " + MODRM_RIP[modrm]
            arg = 0x94000 + off - va_delta
            out.append(f"{head} @rip32:{arg:#x} {comment}".rstrip())
            continue
        m = SCALAR_CMP_RE.match(line.strip())
        if m:
            off, comment = int(m.group(2), 16), m.group(3) or ""
            # Trailing imm8: RIP is one byte past the disp field end.
            arg = 0x94000 + off - va_delta - 1
            out.append(f"48 83 3d @rip32:{arg:#x} 00 {comment}".rstrip())
            continue
        out.append(line)
    return out


def imm64_bytes(val):
    return " ".join(f"{b:02x}" for b in struct.pack("<Q", val))


def rewrite_imm32_addr(lines, host, target):
    """imm32 add/sub of an address -> mov r8,imm64; op reg,r8.

    Needed when either base is 0x100000000 (imm32 sign-extends).
    r8 is dead at every one of these sites in the core.
    """
    out_base = host["base"] + 0x50000          # output buffer VA
    funcs = host["base"] + 0x91000             # function table VA
    code_va = target["base"] + target["code_delta"]
    globals_va = target["globals"]
    rules = [
        # (exact code, replacement lines)
        ("48 2d 00 00 45 00",
         [f"49 b8 {imm64_bytes(out_base)} ; mov r8,output buffer",
          "4c 29 c0 ; sub rax,r8"]),
        ("48 05 00 00 40 00",
         [f"49 b8 {imm64_bytes(code_va)} ; mov r8,generated code base",
          "4c 01 c0 ; add rax,r8"]),
        ("48 81 ea 00 00 45 00",
         [f"49 b8 {imm64_bytes(out_base)} ; mov r8,output buffer",
          "4c 29 c2 ; sub rdx,r8"]),
        ("48 81 c2 04 00 40 00",
         [f"49 b8 {imm64_bytes(code_va + 4)} ; mov r8,generated code base+4",
          "4c 01 c2 ; add rdx,r8"]),
        ("48 05 00 10 49 00",
         [f"49 b8 {imm64_bytes(funcs)} ; mov r8,function table",
          "4c 01 c0 ; add rax,r8"]),
        ("48 81 c1 00 10 49 00",
         [f"49 b8 {imm64_bytes(funcs)} ; mov r8,function table",
          "4c 01 c1 ; add rcx,r8"]),
    ]
    if globals_va is not None:
        rules.append(
            ("48 05 00 00 41 00",
             [f"49 b8 {imm64_bytes(globals_va)} ; mov r8,globals",
              "4c 01 c0 ; add rax,r8"]))
        rules.append(
            ("48 05 08 00 41 00",
             [f"49 b8 {imm64_bytes(globals_va + 8)} ; mov r8,globals tag slot",
              "4c 01 c0 ; add rax,r8"]))
    out = []
    for line in lines:
        code = line.split(";")[0].strip()
        replaced = False
        for exact, repl in rules:
            if code == exact:
                out.extend(repl)
                replaced = True
                break
        if not replaced:
            out.append(line)
    return out


def patch_tpl_lengths(lines, tpl_len):
    """mov ecx,N right after mov rsi,tpl_X -> target template length."""
    out = []
    pending = None
    for line in lines:
        m = re.search(r"@addr64:(tpl_[a-z0-9_]+)", line)
        if m:
            pending = m.group(1)
            out.append(line)
            continue
        m = re.match(r"^b9 [0-9a-f]{2} 00 00 00(\s*;.*)?$", line.strip())
        if m and pending in tpl_len and tpl_len[pending] is not None:
            n = tpl_len[pending]
            out.append(f"b9 {n:02x} 00 00 00 ; mov ecx,{n} "
                       f"({pending} length)")
            pending = None
            continue
        if line.strip() and not line.strip().startswith(";"):
            pending = None
        out.append(line)
    return out


def code_of(line):
    return line.split(";")[0].strip()


def replace_block(lines, old_codes, new_lines, count=1):
    """Replace the first subsequence whose code parts equal old_codes."""
    codes = [code_of(l) for l in lines]
    for i in range(len(lines) - len(old_codes) + 1):
        if codes[i:i + len(old_codes)] == old_codes:
            return lines[:i] + new_lines + lines[i + len(old_codes):]
    raise SystemExit(f"block not found: {old_codes[:2]}...")


def replace_all_blocks(lines, old_codes, new_lines):
    n = 0
    while True:
        codes = [code_of(l) for l in lines]
        for i in range(len(lines) - len(old_codes) + 1):
            if codes[i:i + len(old_codes)] == old_codes:
                lines = lines[:i] + new_lines + lines[i + len(old_codes):]
                n += 1
                break
        else:
            return lines, n


def outbuf_mov():
    return "48 ba 00 00 45 00 00 00 00 00 ; mov rdx,output buffer"


def entry_patch_lines(target_name, target):
    if target_name.startswith("windows"):
        return ["48 2d 00 00 40 00 ; sub rax,0x400000 (entry RVA)",
                outbuf_mov(),
                "89 42 68 ; mov [rdx+0x68],eax (AddressOfEntryPoint)"]
    if target_name == "macos-x86_64":
        # LC_UNIXTHREAD: rip field holds the absolute entry address.
        return [outbuf_mov(),
                "48 89 82 a0 01 00 00 ; mov [rdx+416],rax (patch rip)"]
    if target_name.startswith("macos"):
        return [f"49 b8 {imm64_bytes(target['base'])} ; mov r8,image base",
                "4c 29 c0 ; sub rax,r8 (entry offset)",
                outbuf_mov(),
                "48 89 82 a8 01 00 00 ; mov [rdx+424],rax (LC_MAIN entryoff)"]
    return [outbuf_mov(),
            "48 89 42 18 ; mov [rdx+24],rax (patch e_entry)"]


def size_patch_lines(target_name, target):
    if target_name.startswith("windows"):
        return ["50 ; push rax (output size)",
                "48 2d 00 04 00 00 ; sub rax,0x400 (header)",
                "48 05 ff 01 00 00 ; add rax,0x1ff",
                "48 25 00 fe ff ff ; and rax,-512 (raw size)",
                outbuf_mov(),
                "89 42 5c ; mov [rdx+0x5c],eax (SizeOfCode)",
                "89 82 58 01 00 00 ; mov [rdx+0x158],eax (SizeOfRawData)",
                "58 ; pop rax"]
    if target_name == "macos-x86_64":
        return [outbuf_mov(),
                "48 89 82 98 00 00 00 ; mov [rdx+152],rax (__TEXT filesize)"]
    if target_name.startswith("macos"):
        return [outbuf_mov(),
                "48 89 82 98 00 00 00 ; mov [rdx+152],rax (__TEXT filesize)",
                "48 2d " + " ".join(f"{b:02x}" for b in
                                    struct.pack("<I",
                                                target["header_len"])) +
                f" ; sub rax,{target['header_len']} (header)",
                "48 89 82 d8 00 00 00 ; mov [rdx+216],rax (section size)"]
    return [outbuf_mov(),
            "48 89 42 60 ; mov [rdx+96],rax (p_filesz)",
            "48 c7 c0 00 20 01 01 ; mov rax,0x1020000 (globals+heap)",
            "48 89 42 68 ; mov [rdx+104],rax (p_memsz)"]


def mac_syscall_swaps(lines):
    """Linux syscall sequences -> macOS BSD numbers + carry-flag error."""
    lines = replace_block(lines,
        ["31 c0", "31 ff", "0f 05", "48 85 c0",
         "0f 84 @rel32:read_done", "0f 8c @rel32:error"],
        ["b8 03 00 00 02 ; mov eax,0x2000003 (read)",
         "31 ff ; xor edi,edi (stdin)",
         "0f 05 ; syscall",
         "0f 82 @rel32:error ; jc error (BSD error flag)",
         "48 85 c0 ; test rax,rax",
         "0f 84 @rel32:read_done ; je read_done (EOF)"])
    lines = replace_block(lines,
        ["b8 01 00 00 00", "bf 01 00 00 00", "48 89 de",
         "48 8b 14 24", "0f 05", "48 85 c0", "0f 8e @rel32:error"],
        ["b8 04 00 00 02 ; mov eax,0x2000004 (write)",
         "bf 01 00 00 00 ; mov edi,1 (stdout)",
         "48 89 de ; mov rsi,rbx",
         "48 8b 14 24 ; mov rdx,[rsp]",
         "0f 05 ; syscall",
         "0f 82 @rel32:error ; jc error",
         "48 85 c0 ; test rax,rax",
         "0f 8e @rel32:error ; jle error"])
    lines, _ = replace_all_blocks(lines,
        ["b8 3c 00 00 00"],
        ["b8 01 00 00 02 ; mov eax,0x2000001 (exit)"])
    return lines


def assemble_main(regions, host_name, target_name, target):
    main = list(regions["main"])
    error = list(regions["error"])
    if host_name.startswith("windows"):
        frag = read_fragment("host-windows-x86_64.txt")
        read_part = fragment_section(frag, "_start", "write_loop")
        write_part = fragment_section(frag, "write_loop", "error")
        error = fragment_section(frag, "error")
        # main up to read_done: replaced; keep from the init after it.
        i = next(i for i, l in enumerate(main)
                 if l.strip() == "read_done:")
        main = read_part + main[i + 1:]
        i = next(i for i, l in enumerate(main)
                 if l.strip() == "write_loop:")
        main = main[:i] + write_part
    elif host_name.startswith("macos"):
        main = mac_syscall_swaps(main)
        error, _ = replace_all_blocks(error,
            ["b8 01 00 00 00"],
            ["b8 04 00 00 02 ; mov eax,0x2000004 (write)"])
        error, _ = replace_all_blocks(error,
            ["b8 3c 00 00 00"],
            ["b8 01 00 00 02 ; mov eax,0x2000001 (exit)"])
    # Emit the target header template instead of copying our own header.
    main = replace_block(main,
        ["48 be 00 00 40 00 00 00 00 00", "b9 78 00 00 00",
         "e8 @rel32:emit_template"],
        ["48 be @addr64:gen_header_template ; mov rsi,gen_header_template",
         "b9 " + " ".join(f"{b:02x}" for b in
                          struct.pack("<I", target["header_len"])) +
         f" ; mov ecx,{target['header_len']} (header length)",
         "e8 @rel32:emit_template ; call emit_template"])
    # Patch entry point.
    main = replace_block(main,
        ["48 ba 00 00 45 00 00 00 00 00", "48 89 42 18"],
        entry_patch_lines(target_name, target))
    if target_name.startswith("macos"):
        # Pad generated Mach-O to at least 4096 bytes: XNU is reported
        # to refuse smaller files. Padding sits after the exit code.
        # Address constants use the Linux-base placeholders and are
        # relocated by the transforms below like the rest of main.
        main = replace_block(main,
            ["48 a1 10 40 49 00 00 00 00 00",
             "48 2d 00 00 45 00"],
            ["mac_pad_loop:",
             "48 a1 10 40 49 00 00 00 00 00 ; mov rax,[OUTP]",
             "49 b8 00 10 45 00 00 00 00 00 ; mov r8,output buffer+0x1000",
             "4c 39 c0 ; cmp rax,r8",
             "73 @rel8:mac_pad_done ; jae done (size >= 4096)",
             "31 c0 ; xor eax,eax (pad byte)",
             "e8 @rel32:emit1 ; call emit1",
             "eb @rel8:mac_pad_loop ; jmp loop",
             "mac_pad_done:",
             "48 a1 10 40 49 00 00 00 00 00 ; mov rax,[OUTP]",
             "48 2d 00 00 45 00 ; sub rax,output buffer (output size)"])
    if target_name.startswith("windows"):
        # Pad generated PE to a whole number of 512-byte file-alignment
        # units: SizeOfRawData is rounded up to that alignment, and the
        # real Windows loader rejects a file shorter than its raw
        # section (WinError 193; Wine tolerates it). Padding sits after
        # the exit code. Address constants use the Linux-base
        # placeholders and are relocated below like the rest of main.
        main = replace_block(main,
            ["48 a1 10 40 49 00 00 00 00 00",
             "48 2d 00 00 45 00"],
            ["win_pad_loop:",
             "48 a1 10 40 49 00 00 00 00 00 ; mov rax,[OUTP]",
             "48 2d 00 00 45 00 ; sub rax,output buffer (output size)",
             "48 25 ff 01 00 00 ; and rax,0x1ff (size mod 512)",
             "74 @rel8:win_pad_done ; je done (already aligned)",
             "31 c0 ; xor eax,eax (pad byte)",
             "e8 @rel32:emit1 ; call emit1",
             "eb @rel8:win_pad_loop ; jmp loop",
             "win_pad_done:",
             "48 a1 10 40 49 00 00 00 00 00 ; mov rax,[OUTP]",
             "48 2d 00 00 45 00 ; sub rax,output buffer (output size)"])
    # Patch size fields.
    main = replace_block(main,
        ["48 ba 00 00 45 00 00 00 00 00", "48 89 42 60",
         "48 c7 c0 00 20 01 01", "48 89 42 68"],
        size_patch_lines(target_name, target))
    return main, error


def arm_transforms(core, target_name, target):
    """Swap x86 emit sequences in the core for ARM64 emit-helper calls."""
    # Branch/call/patch helpers: replace emit_call_to..patch_here.
    frag = read_fragment("helpers-arm64.txt")
    helpers = fragment_section(frag, "emit_call_to")
    # Drop the other OS's global-access helpers (dead code, and the
    # Linux ones carry a {globals_imm64} placeholder).
    if target_name.startswith("macos"):
        i = next(i for i, l in enumerate(helpers)
                 if l.strip() == "emit_arm_global_load_linux:")
        j = next(i for i, l in enumerate(helpers)
                 if l.strip() == "emit_arm_global_load_macos:")
        helpers = helpers[:i] + helpers[j:]
    else:
        i = next(i for i, l in enumerate(helpers)
                 if l.strip() == "emit_arm_global_load_macos:")
        helpers = helpers[:i]
        if target_name.startswith("windows"):
            helpers = [l.replace("_linux", "_windows") for l in helpers]
    i = next(i for i, l in enumerate(core)
             if l.strip() == "emit_call_to:")
    j = next(i for i, l in enumerate(core)
             if "source scanning helpers" in l)
    core = core[:i] + helpers + [""] + core[j:]
    # push rax (generated) -> str x0,[sp,#-16]!
    core, n = replace_all_blocks(core,
        ["b0 50", "e8 @rel32:emit1"],
        ["e8 @rel32:emit_arm_push ; call emit_arm_push"])
    # for-loop single pushes only
    require(n == 2, f"expected 2 push rax sites, rewrote {n}")
    # mov rax,imm64 (number literal)
    core = replace_block(core,
        ["b0 48", "e8 @rel32:emit1", "b0 b8", "e8 @rel32:emit1",
         "48 89 d8", "e8 @rel32:emit_imm64",
         "48 be @addr64:tpl_tag_int", "b9 03 00 00 00",
         "e8 @rel32:emit_template", "c3"],
        ["48 89 d8 ; mov rax,rbx (value)",
         "e8 @rel32:emit_arm_imm64_x0 ; call emit_arm_imm64_x0",
         "48 be @addr64:tpl_tag_int ; mov rsi,tpl_tag_int",
         "b9 03 00 00 00 ; mov ecx,3",
         "e8 @rel32:emit_template ; call emit_template",
         "c3 ; ret"])
    # global load: index already in rax
    kind = target_name.split("-")[0]
    load = "emit_arm_global_load_" + kind
    store = "emit_arm_global_store_" + kind
    # global load pair (emit_load_var only; primary/assign go through it)
    i = next(i for i, l in enumerate(core) if l.strip() == "emit_load_global:")
    j = next(i for i, l in enumerate(core) if l.strip() == "emit_store_var:")
    core = core[:i] + ["emit_load_global:",
                       f"48 8b 44 24 08 ; mov rax,[rsp+8] (index)",
                       f"e9 @rel32:{load} ; jmp {load} (index in rax)",
                       ""] + core[j:]
    # frame load/store pair and global store: replace emit_load_var /
    # emit_store_var bodies (the only frame/global emit sites now)
    i = next(i for i, l in enumerate(core) if l.strip() == "emit_load_var:")
    j = next(i for i, l in enumerate(core) if l.strip() == "emit_load_global:")
    core = core[:i] + [
        "emit_load_var:",
        "48 8b 44 24 08 ; mov rax,[rsp+8] (index or disp)",
        "48 83 7c 24 10 00 ; cmp qword [rsp+16],0 (type)",
        "74 @rel8:emit_load_global ; je global",
        "e9 @rel32:emit_arm_frame_load ; jmp emit_arm_frame_load (disp in rax)",
        ""] + core[j:]
    i = next(i for i, l in enumerate(core) if l.strip() == "emit_store_var:")
    j = next(i for i, l in enumerate(core) if l.strip() == "emit_store_global:")
    core = core[:i] + [
        "emit_store_var:",
        "48 83 7c 24 10 00 ; cmp qword [rsp+16],0 (type)",
        "74 @rel8:emit_store_global ; je global",
        "48 8b 44 24 08 ; mov rax,[rsp+8] (disp)",
        "e9 @rel32:emit_arm_frame_store ; jmp emit_arm_frame_store (disp in rax)",
        ""] + core[j:]
    i = next(i for i, l in enumerate(core) if l.strip() == "emit_store_global:")
    j = next(i for i, l in enumerate(core) if "format_error:" in l and l.strip().startswith(";"))
    core = core[:i] + [
        "emit_store_global:",
        "48 8b 44 24 08 ; mov rax,[rsp+8] (index)",
        f"e9 @rel32:{store} ; jmp {store} (index in rax)",
        ""] + core[j:]
    # call-arg stack cleanup: add rsp,imm32 (argc*16 in rax)
    core = replace_block(core,
        ["48 c1 e0 04", "50", "b0 48", "e8 @rel32:emit1", "b0 81",
         "e8 @rel32:emit1", "b0 c4", "e8 @rel32:emit1", "58",
         "e8 @rel32:emit_imm32"],
        ["48 c1 e0 04 ; shl rax,4 (argc pair slots)",
         "e8 @rel32:emit_arm_add_sp ; call emit_arm_add_sp (argc*16 in rax)"])
    # comparison opcode: mov r8d,opcode -> mov x9,opcode
    core = replace_block(core,
        ["59", "51", "b0 41", "e8 @rel32:emit1", "b0 b8",
         "e8 @rel32:emit1", "58", "e8 @rel32:emit_imm32"],
        ["59 ; pop rcx (opcode)",
         "48 89 c8 ; mov rax,rcx (opcode)",
         "e8 @rel32:emit_arm_imm64_x9 ; call emit_arm_imm64_x9"])
    # x86 align no-ops -> ARM padding helpers (defined in helpers fragment)
    core = replace_block(core,
        ["emit_align8:", "c3", "emit_align4:", "c3"],
        ["; emit_align8/emit_align4 come from the ARM helpers fragment"])
    # text literal object address: mov rax,imm64 -> mov x0,imm64
    core = replace_block(core,
        ["58", "48 83 c4 08", "50", "b0 48", "e8 @rel32:emit1",
         "b0 b8", "e8 @rel32:emit1", "58", "e8 @rel32:emit_imm64"],
        ["58 ; pop rax (object address)",
         "48 83 c4 08 ; add rsp,8 (jmp patch, discard)",
         "e8 @rel32:emit_arm_imm64_x0 ; call emit_arm_imm64_x0"])
    return core


def tpl_exit_len(target):
    if target["arch"] == "arm64":
        return 20 if target["runtime"] == "runtime-windows-arm64.txt" else 12
    return 25 if target["runtime"] == "runtime-windows-x86_64.txt" else 9


def build_variant(host_name, target_name, regions, name=None):
    host, target = HOSTS[host_name], TARGETS[target_name]
    main, error = assemble_main(regions, host_name, target_name, target)
    core = list(regions["core"])
    if target["arch"] == "arm64":
        core = arm_transforms(core, target_name, target)
        templates = read_fragment("templates-arm64.txt")
        tpl_len = dict(TPL_LEN_ARM)
    else:
        templates = list(regions["templates"])
        tpl_len = dict(TPL_LEN_X86)
    tpl_len["tpl_exit"] = tpl_exit_len(target)
    if target["runtime"]:
        runtime = read_fragment(target["runtime"])
        # runtime fragment starts with tpl_exit; templates region in
        # the base listing also holds tpl_exit..runtime_template.
        tpl_part = fragment_section(runtime, "tpl_exit",
                                    "runtime_template")
        runtime_part = fragment_section(runtime, "runtime_template")
        if target["arch"] == "x86":
            templates = tpl_part + templates[2:]
        else:
            templates = tpl_part + templates
        runtime = runtime_part
    else:
        runtime = list(regions["runtime"])
    # Generated header template data (tokens zeroed; patched at runtime).
    gen_header = []
    for line in read_fragment(target["header"]):
        line = re.sub(r"@(filesz64|fileszminus64:\d+)",
                      "00 00 00 00 00 00 00 00", line)
        line = re.sub(r"@(rawsize32|filesz32)", "00 00 00 00", line)
        gen_header.append(line)
    gen_header = (["gen_header_template:"] + gen_header +
                  ["gen_header_end:"])
    body = main + error + core + templates + runtime + gen_header
    # Mechanical transforms on the code body (not the host header).
    body = patch_tpl_lengths(body, tpl_len)
    body = rip_relative_scalars(body, host["va_delta"])
    body = rewrite_imm32_addr(body, host, target)
    body = relocate_imm64(body, host["base"])
    if target["arch"] == "arm64" and target["globals"] is not None:
        body = [l.replace("{globals_imm64}",
                          imm64_bytes(target["globals"])) for l in body]
    header = read_fragment(host["header"])
    prose = [
        f"ZandP stage-0 compiler variant: {target_name} (native)",
        "=" * 70,
        "Generated by tools/make_variants.py from the hand-encoded core",
        "listing (src/core/stage0-listing.txt) and hand-encoded fragments in",
        "src/fragments/. Every instruction byte was encoded by hand; the",
        "generator only splices fragments and relocates address",
        "constants. See docs/stage0-internals.md.",
        "",
    ]
    listing = prose + header + body
    LISTINGS.mkdir(parents=True, exist_ok=True)
    HEX.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(parents=True, exist_ok=True)
    name = name or f"zandp-{target_name}"
    listing_path = LISTINGS / f"{name}-listing.txt"
    listing_path.write_text("\n".join(listing) + "\n")
    hex_path = HEX / f"{name}.hex"
    gen_runtime = target["base"] + target["code_delta"] + \
        target["header_len"]
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "resolve_labels.py"),
         "--listing", str(listing_path), "--out", str(hex_path),
         "--base", hex(host["base"]), "--va-delta", hex(host["va_delta"]),
         "--gen-runtime", hex(gen_runtime)],
        check=True, capture_output=True, text=True)
    # Hex-to-binary transcription (mechanical, as with stage0.hex).
    data = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "",
                                hex_path.read_text()))
    bin_path = DIST / (name + (".exe" if host_name.startswith("windows")
                               else ""))
    if host_name.startswith("windows"):
        # SizeOfRawData is rounded up to the 512-byte file alignment;
        # pad the file to match or the Windows loader rejects it.
        raw = (len(data) - 0x400 + 0x1FF) & ~0x1FF
        data = data + bytes(0x400 + raw - len(data))
    bin_path.write_bytes(data)
    bin_path.chmod(0o755)
    return bin_path, len(data)



def data_regions(target_name, target, regions):
    """Templates + runtime + generated-header data for a target."""
    templates = read_fragment("templates-arm64.txt")
    runtime = read_fragment(target["runtime"])
    tpl_part = fragment_section(runtime, "tpl_exit", "runtime_template")
    runtime_part = fragment_section(runtime, "runtime_template")
    templates = tpl_part + templates
    gen_header = []
    for line in read_fragment(target["header"]):
        line = re.sub(r"@(filesz64|fileszminus64:\d+)",
                      "00 00 00 00 00 00 00 00", line)
        line = re.sub(r"@(rawsize32|filesz32)", "00 00 00 00", line)
        gen_header.append(line)
    gen_header = ["gen_header_template:"] + gen_header + ["gen_header_end:"]
    return templates + runtime_part + gen_header


def listing_label_offsets(lines):
    labels, offset = {}, 0
    sizes = {"rel32": 4, "rel8": 1, "addr64": 8, "genaddr64": 8,
             "len32": 4, "filesz64": 8, "fileszminus64": 8,
             "rawsize32": 4, "filesz32": 4, "armb": 4, "armbl": 4,
             "armbc": 4, "armadr": 4, "armadrp": 4, "armaddlo": 4}
    for line in lines:
        code = line.split(";", 1)[0].strip()
        if not code:
            continue
        m = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*):", code)
        if m:
            labels[m.group(1)] = offset
            continue
        for tok in code.split():
            if re.fullmatch(r"[0-9a-f]{2}", tok):
                offset += 1
            elif tok.startswith("@"):
                offset += sizes[tok[1:].split(":", 1)[0]]
    return labels


def build_native_arm(variant, regions):
    """ARM64 host compiler: translated core + hand-encoded shim."""
    sys.path.insert(0, str(ROOT / "tools"))
    import arm64_host
    target = TARGETS[variant]
    os_name = variant.split("-")[0]
    host_base = target["base"]
    va_delta = 0xC00 if os_name == "windows" else 0
    # Common main middle (init, emit header/runtime, parse, patch),
    # with host read/write/error replaced by the ARM64 shim fragment.
    main, _error = assemble_main(regions, "linux-x86_64", variant, target)
    i = next(i for i, l in enumerate(main) if l.strip() == "read_done:")
    j = next(i for i, l in enumerate(main) if l.strip() == "write_loop:")
    middle = ["read_done:"] + main[i + 1:j] + \
        ["e9 @rel32:write_loop ; jmp write_loop"]
    core = arm_transforms(list(regions["core"]), variant, target)
    tpl_len = dict(TPL_LEN_ARM)
    tpl_len["tpl_exit"] = tpl_exit_len(target)
    body_x86 = patch_tpl_lengths(middle + core, tpl_len)
    data = data_regions(variant, target, regions)
    offsets = listing_label_offsets(data)
    gen_runtime = target["base"] + target["code_delta"] + \
        target["header_len"]
    genaddr = {label: gen_runtime + offsets[label] -
               offsets["runtime_template"]
               for label in ("runtime_print_int", "runtime_print_str",
                             "runtime_divzero", "runtime_print_value",
                             "runtime_add", "runtime_cmp",
                             "runtime_check_int1", "runtime_check_int2",
                             "runtime_len", "runtime_ord",
                             "runtime_index", "runtime_list_new",
                             "runtime_append", "runtime_pop",
                             "runtime_index_set", "runtime_dict_new",
                             "runtime_dict_put", "runtime_has",
                             "runtime_dict_snapshot", "runtime_input",
                             "runtime_int", "runtime_chr", "runtime_str",
                             "runtime_substr")}
    len32 = {("runtime_template", "runtime_end"):
             offsets["runtime_end"] - offsets["runtime_template"]}
    translated = arm64_host.translate(
        body_x86, host_base, target["base"],
        target["base"] + target["code_delta"], genaddr, len32)
    header = read_fragment(target["header"])
    if os_name == "macos":
        # The compiler needs its buffers in __DATA: widen it from the
        # generated-program 64 KiB to cover source/output/tables/stack
        # (vmaddr 0x100010000, vmsize 0xf0000, to 0x100100000).
        seen = 0
        widened = []
        for line in header:
            if line.startswith("00 00 01 00 00 00 00 00"):
                seen += 1
                if seen == 2:
                    line = ("00 00 0f 00 00 00 00 00"
                            "                         ; vmsize 0xf0000 "
                            "(compiler buffers)")
            widened.append(line)
        header = widened
    shim = read_fragment(f"host-{variant}.txt")
    prose = [
        f"ZandP stage-0 compiler variant: {variant} (native)",
        "=" * 70,
        "Generated by tools/make_variants.py. The parser/codegen core is",
        "the hand-encoded x86-64 listing (src/core/stage0-listing.txt)",
        "translated instruction by instruction to ARM64 by",
        "tools/arm64_host.py, a disclosed mechanical aid; the host I/O",
        "shim, header, templates, and runtime are hand-encoded",
        "fragments in src/fragments/. See docs/stage0-internals.md.",
        "",
    ]
    listing = prose + header + shim + translated + data
    LISTINGS.mkdir(parents=True, exist_ok=True)
    HEX.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(parents=True, exist_ok=True)
    name = f"zandp-{variant}"
    listing_path = LISTINGS / f"{name}-listing.txt"
    listing_path.write_text("\n".join(listing) + "\n")
    hex_path = HEX / f"{name}.hex"
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "resolve_labels.py"),
         "--listing", str(listing_path), "--out", str(hex_path),
         "--base", hex(host_base), "--va-delta", hex(va_delta),
         "--gen-runtime", hex(gen_runtime)],
        check=True, capture_output=True, text=True)
    data_bytes = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "",
                                      hex_path.read_text()))
    bin_path = DIST / (name + (".exe" if os_name == "windows" else ""))
    if os_name == "windows":
        raw = (len(data_bytes) - 0x400 + 0x1FF) & ~0x1FF
        data_bytes = data_bytes + bytes(0x400 + raw - len(data_bytes))
    bin_path.write_bytes(data_bytes)
    bin_path.chmod(0o755)
    return bin_path, len(data_bytes)


def main():
    regions = base_regions()
    variants = sys.argv[1:] or VARIANTS
    for variant in variants:
        if variant not in VARIANTS:
            raise SystemExit(f"unknown variant {variant}; "
                             f"choose from {', '.join(VARIANTS)}")
        if variant.endswith("arm64"):
            path, size = build_native_arm(variant, regions)
        else:
            path, size = build_variant(variant, variant, regions)
        print(f"{path.name}: {size} bytes")


if __name__ == "__main__":
    main()
