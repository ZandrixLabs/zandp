#!/usr/bin/env python3
"""Translate the hand-encoded x86-64 compiler core to an ARM64 host.

Transparency note: the parser/codegen core in src/core/stage0-listing.txt
and the emit helpers in src/fragments/helpers-arm64.txt are hand-encoded
x86-64. An ARM64 host compiler cannot run those bytes, so this script
translates that listing instruction by instruction into ARM64, using the
register map and encoding formulas below. It is a mechanical aid, in the
same disclosed category as tools/resolve_labels.py and the fragment
splicing in tools/make_variants.py: no C, assembler, or compiler is
involved, and the generated ARM64 listing is written to
src/generated/listings/ where every word can be inspected. The ARM64
host I/O shims, headers, templates, and generated-program runtimes are
hand-encoded fragments in src/fragments/, like the x86-64 ones.

Register map (callee-saved, so OS calls cannot clobber compiler state):
  rax=x19 rbx=x20 rcx=x21 rdx=x22 rsi=x23 rdi=x24 r8=x25 r12=x26
  rsp=x28 (virtual stack pointer, 8-byte slots, in the image tail;
  the real sp stays 16-byte aligned for OS calls)
Scratch: x9, x10. Return address x30 is saved on the virtual stack
around every translated call, mirroring the x86-64 call push.
"""
import re

REG = {"rax": 19, "rbx": 20, "rcx": 21, "rdx": 22, "rsi": 23,
       "rdi": 24, "r8": 25, "r12": 26, "rsp": 28,
       "eax": 19, "ebx": 20, "ecx": 21, "edx": 22, "esi": 23,
       "edi": 24, "al": 19, "bl": 20, "cl": 21, "dl": 22}
SCALAR = {"CUR": 0x494000, "ENDP": 0x494008, "OUTP": 0x494010,
          "NVAR": 0x494018, "NFUNC": 0x494020, "NLOCAL": 0x494028,
          "NPARAM": 0x494030, "INFUNC": 0x494038, "NAMELEN": 0x494040,
          "SAVED": 0x494048, "LOOPCTX": 0x494050, "POOLPTR": 0x494058,
          "NAMEBUF": 0x493000, "VARS": 0x490000, "FUNCS": 0x491000,
          "LOCALS": 0x492000, "PARAMS": 0x492800}
COND = {"je": 0, "jne": 1, "jae": 2, "jb": 3, "jbe": 9, "ja": 8,
        "jl": 11, "jle": 13, "jg": 12, "jge": 10, "jns": 5}
X9, X10, XZR = 9, 10, 31


def w(word, text):
    b = " ".join(f"{(word >> (8 * i)) & 0xff:02x}" for i in range(4))
    return f"{b:<48} ; {text}"


def add_imm(rd, rn, imm):
    return 0x91000000 | (imm & 0xfff) << 10 | rn << 5 | rd


def sub_imm(rd, rn, imm):
    return 0xD1000000 | (imm & 0xfff) << 10 | rn << 5 | rd


def add_reg(rd, rn, rm):
    return 0x8B000000 | rm << 16 | rn << 5 | rd


def sub_reg(rd, rn, rm):
    return 0xCB000000 | rm << 16 | rn << 5 | rd


def adds_imm(rd, rn, imm):
    return 0xB1000000 | (imm & 0xfff) << 10 | rn << 5 | rd


def subs_imm(rd, rn, imm):
    return 0xF1000000 | (imm & 0xfff) << 10 | rn << 5 | rd


def adds_reg(rd, rn, rm):
    return 0xAB000000 | rm << 16 | rn << 5 | rd


def subs_reg(rd, rn, rm):
    return 0xEB000000 | rm << 16 | rn << 5 | rd


def cmp_imm(rn, imm):
    return 0xF1000000 | (imm & 0xfff) << 10 | rn << 5 | XZR


def cmp_reg(rn, rm):
    return 0xEB000000 | rm << 16 | rn << 5 | XZR


def mov_reg(rd, rm):
    return 0xAA0003E0 | rm << 16 | rd


def mov64(rd, val, out, text):
    val &= (1 << 64) - 1
    chunks = [(val >> (16 * i)) & 0xffff for i in range(4)]
    if val < 0x10000:
        out.append(w(0xD2800000 | chunks[0] << 5 | rd,
                     f"mov x{rd},#{val:#x} ({text})"))
        return
    if val >> 48 == 0xffff and (val & 0xffff) != 0xffff:
        # movn with the low chunk inverted, then movk the rest if needed
        out.append(w(0x92800000 | (~chunks[0] & 0xffff) << 5 | rd,
                     f"movn x{rd},#{~chunks[0] & 0xffff:#x} ({text})"))
        for i in (1, 2):
            if chunks[i] != 0xffff:
                out.append(w(0xF2800000 | i << 21 | chunks[i] << 5 | rd,
                             f"movk x{rd},#{chunks[i]:#x},lsl #{16*i}"))
        return
    first = True
    for i, c in enumerate(chunks):
        if c == 0 and not first:
            continue
        if first:
            out.append(w(0xD2800000 | i << 21 | c << 5 | rd,
                         f"movz x{rd},#{c:#x},lsl #{16*i} ({text})"))
            first = False
        else:
            out.append(w(0xF2800000 | i << 21 | c << 5 | rd,
                         f"movk x{rd},#{c:#x},lsl #{16*i}"))


def ldr(rd, rn, off, size=8):
    if size == 8:
        base, scale = 0xF9400000, 8
    elif size == 4:
        base, scale = 0xB9400000, 4
    else:
        base, scale = 0x39400000, 1
    if off >= 0 and off % scale == 0 and off // scale < 4096:
        return base | (off // scale) << 10 | rn << 5 | rd
    ubase = {8: 0xF8400000, 4: 0xB8400000, 1: 0x38400000}[size]
    return ubase | (off & 0x1ff) << 12 | rn << 5 | rd


def str_(rd, rn, off, size=8):
    if size == 8:
        base, scale = 0xF9000000, 8
    elif size == 4:
        base, scale = 0xB9000000, 4
    else:
        base, scale = 0x39000000, 1
    if off >= 0 and off % scale == 0 and off // scale < 4096:
        return base | (off // scale) << 10 | rn << 5 | rd
    ubase = {8: 0xF8000000, 4: 0xB8000000, 1: 0x38000000}[size]
    return ubase | (off & 0x1ff) << 12 | rn << 5 | rd


class Translator:
    def __init__(self, host_base, target_base, target_code_va,
                 genaddr, len32):
        self.host_base = host_base
        self.target_base = target_base
        self.target_code_va = target_code_va
        self.genaddr = genaddr      # label -> generated-program address
        self.len32 = len32          # (a, b) -> byte length
        self.out = []
        self.offset = 0  # bytes emitted; header+shim are 4-aligned

    def host_addr(self, x86_addr):
        return self.host_base + (x86_addr - 0x400000)

    def const(self, val, comment):
        """Relocate an absolute constant from the x86-64 listing."""
        if "globals" in comment and val == 0x410000:
            return val
        if 0x410000 <= val < 0x500000:
            return self.host_addr(val)
        if val == 0x400000 and "entry RVA" in comment:
            return self.target_base
        if val == 0x400000:
            return self.target_code_va
        if val == 0x400004:
            return self.target_code_va + 4
        return val

    def emit(self, word, text):
        self.align()
        self.out.append(w(word, text))
        self.offset += 4

    def align(self):
        pad = (-self.offset) % 4
        if pad:
            self.out.append(" ".join(["00"] * pad) +
                            " " * (48 - 3 * pad) + "; alignment padding")
            self.offset += pad

    def load_const(self, rd, val, text):
        self.align()
        before = len(self.out)
        mov64(rd, val, self.out, text)
        self.offset += 4 * (len(self.out) - before)

    def addr_of(self, mem, scratch=X9):
        """Emit address computation for a memory operand if complex.
        Returns (base_reg, offset)."""
        inner = mem[1:-1].strip()
        inner = re.sub(r"^(qword|byte)\s+", "", inner)
        m = re.fullmatch(r"([A-Z]+)(?:\+(\d+))?", inner)
        if m and m.group(1) in SCALAR:
            addr = self.host_addr(SCALAR[m.group(1)] +
                                  int(m.group(2) or 0))
            self.load_const(scratch, addr, inner)
            return scratch, 0
        parts = inner.split("+")
        if len(parts) == 1 and parts[0] in REG:
            return REG[parts[0]], 0
        if len(parts) == 2 and parts[0] in REG and \
                re.fullmatch(r"\d+|0x[0-9a-f]+", parts[1]):
            return REG[parts[0]], int(parts[1], 0)
        if len(parts) == 2 and parts[0] in REG and parts[1] in REG:
            self.emit(add_reg(scratch, REG[parts[0]], REG[parts[1]]),
                      f"add x{scratch},x{REG[parts[0]]},x{REG[parts[1]]} ({inner})")
            return scratch, 0
        if len(parts) == 3 and parts[0] in REG and parts[1] in REG \
                and parts[2].isdigit():
            self.emit(add_reg(scratch, REG[parts[0]], REG[parts[1]]),
                      f"add x{scratch},x{REG[parts[0]]},x{REG[parts[1]]} ({inner})")
            return scratch, int(parts[2])
        raise SystemExit(f"arm64_host: bad memory operand {mem!r}")

    def load_mem(self, rd, mem, size=8):
        base, off = self.addr_of(mem, X10 if rd == X9 else X9)
        self.emit(ldr(rd, base, off, size),
                  f"ldr{'b' if size == 1 else ''} x{rd},[x{base},#{off}]")

    def store_mem(self, mem, rs, size=8):
        base, off = self.addr_of(mem, X10 if rs == X9 else X9)
        self.emit(str_(rs, base, off, size),
                  f"str{'b' if size == 1 else ''} x{rs},[x{base},#{off}]")

    def parse_imm(self, s, comment):
        s = s.strip()
        if s.startswith("'") and len(s) >= 3:
            return ord(s[1])
        if s == "output buffer":
            return self.host_addr(0x450000)
        return self.const(int(s, 0), comment)

    def translate_line(self, line):
        raw = line.rstrip("\n")
        if not raw.strip():
            self.out.append("")
            return
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*:", raw.strip()):
            self.align()
            self.out.append(raw.strip())
            return
        if raw.strip().startswith(";"):
            self.out.append(raw)
            return
        code, _, comment = raw.partition(";")
        code, comment = code.strip(), comment.strip()
        if not code:
            self.out.append(raw)
            return
        # Embedded data (keyword strings, tables): copy bytes verbatim.
        if comment.startswith('"') or comment.startswith("sete setne") \
                or comment.startswith("inverted conds"):
            self.out.append(raw)
            self.offset += len(code.split())
            return
        # Strip a trailing parenthetical note, but not cmp al,'('.
        mnemonic_text = re.sub(r"\s+\([^)]*\)\s*$", "", comment)
        parts = mnemonic_text.split(None, 1)
        mn = parts[0]
        ops = parts[1].strip() if len(parts) > 1 else ""
        # Branch/call target comes from the code token, not the comment.
        tok = re.search(r"@rel(?:32|8):([A-Za-z_][A-Za-z0-9_]*)", code)
        target = tok.group(1) if tok else None

        if mn in COND:
            self.align(); self.out.append(f"@armbc:{COND[mn]}:{target:<38} ; b.{mn} {target}"); self.offset += 4
            return
        if mn == "jmp":
            self.align(); self.out.append(f"@armb:{target:<42} ; b {target}"); self.offset += 4
            return
        if mn == "call":
            self.emit(sub_imm(28, 28, 8), "sub x28,x28,#8 (save x30)")
            self.emit(str_(30, 28, 0), "str x30,[x28]")
            self.align(); self.out.append(f"@armbl:{target:<41} ; bl {target}"); self.offset += 4
            self.emit(ldr(30, 28, 0), "ldr x30,[x28]")
            self.emit(add_imm(28, 28, 8), "add x28,x28,#8")
            return
        if mn == "ret":
            self.emit(0xD65F03C0, "ret")
            return
        if mn == "push":
            self.emit(sub_imm(28, 28, 8), f"sub x28,x28,#8 (push {ops})")
            if ops in REG:
                self.emit(str_(REG[ops], 28, 0), f"str x{REG[ops]},[x28]")
            else:
                self.load_const(X9, int(ops, 0), f"push {ops}")
                self.emit(str_(X9, 28, 0), "str x9,[x28]")
            return
        if mn == "pop":
            self.emit(ldr(REG[ops], 28, 0), f"ldr x{REG[ops]},[x28] (pop {ops})")
            self.emit(add_imm(28, 28, 8), "add x28,x28,#8")
            return
        if mn == "syscall":
            raise SystemExit("arm64_host: syscall in translated core; "
                             "host I/O must come from a fragment")
        if mn == "sete":
            self.emit(0x9A9F17E0 | X9, "cset x9,eq")
            self.emit(0xB3400000 | 7 << 10 | X9 << 5 | REG["rax"],
                      "bfi x19,x9,#0,#8 (sete al)")
            return
        if mn == "neg":
            r = REG[ops]
            self.emit(0xEB0003E0 | r << 16 | r, f"negs x{r},x{r}")
            return
        if mn == "div":
            r = REG[ops]
            self.emit(0x9AC00800 | r << 16 | 19 << 5 | X9,
                      f"udiv x9,x19,x{r}")
            self.emit(0x9B008000 | r << 16 | 19 << 10 | X9 << 5 | 22,
                      f"msub x22,x9,x{r},x19 (remainder)")
            self.emit(mov_reg(19, X9), "mov x19,x9 (quotient)")
            return
        if mn in ("inc", "dec"):
            delta = 1 if mn == "inc" else -1
            if ops.startswith("qword "):
                mem = ops[6:]
                self.load_mem(X9, mem)
                self.emit(adds_imm(X9, X9, 1) if delta > 0
                          else subs_imm(X9, X9, 1), f"{mn}s x9")
                self.store_mem(mem, X9)
            else:
                r = REG[ops]
                self.emit(adds_imm(r, r, 1) if delta > 0
                          else subs_imm(r, r, 1), f"{mn}s x{r}")
            return
        if mn == "test":
            a, b = [s.strip() for s in ops.split(",", 1)]
            if a in ("al", "cl", "dl"):
                self.emit(0x92000000 | 7 << 10 | REG[a] << 5 | X9,
                          f"and x9,x{REG[a]},#0xff")
                self.emit(cmp_imm(X9, 0), "cmp x9,#0")
            else:
                self.emit(cmp_imm(REG[a], 0), f"cmp x{REG[a]},#0 (test {a},{b})")
            return
        if mn == "xor":
            a, b = [s.strip() for s in ops.split(",", 1)]
            if a == b:
                self.emit(mov_reg(REG[a], XZR), f"mov x{REG[a]},#0 (xor {a},{b})")
                return
            raise SystemExit(f"arm64_host: xor {ops}")
        if mn in ("shl", "shr", "sar"):
            a, b = [s.strip() for s in ops.split(",", 1)]
            r = REG[a]
            if b == "cl":
                self.emit(0x9AC02400 | REG["rcx"] << 16 | r << 5 | r,
                          f"lsr x{r},x{r},x{REG['rcx']}")
            elif mn == "shl":
                s = int(b)
                self.emit(0xAB000000 | r << 16 | s << 10 | XZR << 5 | r,
                          f"lsl x{r},x{r},#{s}")
            elif mn == "shr":
                s = int(b)
                self.emit(0xD3400000 | s << 16 | 63 << 10 | r << 5 | r,
                          f"lsr x{r},x{r},#{s}")
            else:
                s = int(b)
                self.emit(0x93400000 | s << 16 | 63 << 10 | r << 5 | r,
                          f"asr x{r},x{r},#{s}")
            return
        if mn == "imul":
            fields = [s.strip() for s in ops.split(",")]
            if len(fields) == 3:
                rd, rn, imm = REG[fields[0]], REG[fields[1]], int(fields[2])
                self.load_const(X9, imm, "imul factor")
                self.emit(0x9B007C00 | X9 << 16 | rn << 5 | rd,
                          f"mul x{rd},x{rn},x9")
            elif fields[1].startswith("["):
                self.load_mem(X9, fields[1])
                rd = REG[fields[0]]
                self.emit(0x9B007C00 | X9 << 16 | rd << 5 | rd,
                          f"mul x{rd},x{rd},x9")
            else:
                rd, rm = REG[fields[0]], REG[fields[1]]
                self.emit(0x9B007C00 | rm << 16 | rd << 5 | rd,
                          f"mul x{rd},x{rd},x{rm}")
            return
        if mn == "lea":
            a, b = [s.strip() for s in ops.split(",", 1)]
            base, off = self.addr_of(b)
            if off:
                self.emit(add_imm(REG[a], base, off),
                          f"add x{REG[a]},x{base},#{off} (lea {a},{b})")
            elif REG[a] != base:
                self.emit(mov_reg(REG[a], base), f"mov x{REG[a]},x{base} (lea)")
            return
        if mn == "movzx":
            a, b = [s.strip() for s in ops.split(",", 1)]
            if b == "al":
                self.emit(0x92000000 | 7 << 10 | 19 << 5 | 19,
                          "and x19,x19,#0xff (movzx rax,al)")
            elif b.startswith("byte "):
                self.load_mem(REG[a], b[5:], size=1)
            else:
                raise SystemExit(f"arm64_host: movzx {ops}")
            return
        if mn == "cmp":
            self.translate_cmp(ops, comment)
            return
        if mn in ("add", "sub", "and", "or"):
            self.translate_alu(mn, ops, comment)
            return
        if mn == "mov":
            self.translate_mov(ops, comment, code)
            return
        raise SystemExit(f"arm64_host: unhandled {mnemonic_text!r} in {raw!r}")

    def split_ops(self, ops):
        # Split on the first comma not inside brackets or quotes.
        depth, quote = 0, False
        for i, ch in enumerate(ops):
            if ch == "'":
                quote = not quote
            elif not quote and ch == "[":
                depth += 1
            elif not quote and ch == "]":
                depth -= 1
            elif not quote and depth == 0 and ch == ",":
                return ops[:i].strip(), ops[i + 1:].strip()
        raise SystemExit(f"arm64_host: cannot split {ops!r}")

    def translate_cmp(self, ops, comment):
        a, b = self.split_ops(ops)
        if a.startswith("byte "):
            self.load_mem(X9, a[5:], size=1)
            self.emit(cmp_imm(X9, self.parse_imm(b, comment)),
                      f"cmp x9,#{self.parse_imm(b, comment)} ({ops})")
            return
        if a.startswith("qword "):
            self.load_mem(X9, a[6:])
            self.emit(cmp_imm(X9, int(b, 0)), f"cmp x9,#{b} ({ops})")
            return
        if a in ("al", "cl"):
            if b.startswith("["):
                # Load first: addr_of uses x9 as its scratch.
                self.load_mem(X10, b, size=1)
            self.emit(0x92000000 | 7 << 10 | REG[a] << 5 | X9,
                      f"and x9,x{REG[a]},#0xff")
            if b in REG:
                self.emit(0x92000000 | 7 << 10 | REG[b] << 5 | X10,
                          f"and x10,x{REG[b]},#0xff")
                self.emit(cmp_reg(X9, X10), f"cmp x9,x10 ({ops})")
            elif b.startswith("["):
                self.emit(cmp_reg(X9, X10), f"cmp x9,x10 ({ops})")
            else:
                v = self.parse_imm(b, comment)
                self.emit(cmp_imm(X9, v), f"cmp x9,#{v} ({ops})")
            return
        r = REG[a]
        if b in REG:
            self.emit(cmp_reg(r, REG[b]), f"cmp x{r},x{REG[b]} ({ops})")
        elif b.startswith("["):
            self.load_mem(X9, b)
            self.emit(cmp_reg(r, X9), f"cmp x{r},x9 ({ops})")
        else:
            v = self.parse_imm(b, comment)
            if 0 <= v < 4096:
                self.emit(cmp_imm(r, v), f"cmp x{r},#{v} ({ops})")
            elif -4096 < v < 0:
                self.emit(0xB1000000 | (-v) << 10 | r << 5 | XZR,
                          f"cmn x{r},#{-v} ({ops})")
            else:
                self.load_const(X9, v, ops)
                self.emit(cmp_reg(r, X9), f"cmp x{r},x9 ({ops})")

    def translate_alu(self, mn, ops, comment):
        a, b = self.split_ops(ops)
        if a in ("al", "dl"):
            v = self.parse_imm(b, comment)
            r = REG[a]
            self.emit(adds_imm(r, r, v) if mn == "add"
                      else subs_imm(r, r, v), f"{mn}s x{r},x{r},#{v} ({ops})")
            return
        if a.startswith("["):
            self.load_mem(X9, a)
            r = REG[b]
            self.emit(subs_reg(X9, X9, r) if mn == "sub"
                      else adds_reg(X9, X9, r), f"{mn}s x9,x9,x{r} ({ops})")
            self.store_mem(a, X9)
            return
        r = REG[a]
        if b in REG:
            word = {"add": adds_reg, "sub": subs_reg}[mn](r, r, REG[b]) \
                if mn in ("add", "sub") else \
                (0xEA000000 if mn == "and" else 0xAA000000) | \
                REG[b] << 16 | r << 5 | r
            self.emit(word, f"{mn} x{r},x{r},x{REG[b]} ({ops})")
        elif b.startswith("["):
            self.load_mem(X9, b)
            self.emit(adds_reg(r, r, X9) if mn == "add"
                      else subs_reg(r, r, X9), f"{mn}s x{r},x{r},x9 ({ops})")
        else:
            v = self.parse_imm(b, comment)
            if mn in ("add", "sub") and 0 <= v < 4096:
                self.emit(adds_imm(r, r, v) if mn == "add"
                          else subs_imm(r, r, v), f"{mn}s x{r},x{r},#{v} ({ops})")
            elif mn == "and" and v > 0 and (v + 1) & v == 0 and v < (1 << 32):
                k = v.bit_length() - 1
                self.emit(0xF2000000 | k << 10 | r << 5 | r,
                          f"and x{r},x{r},#{v:#x} ({ops})")
            else:
                self.load_const(X9, v, ops)
                word = {"add": adds_reg(r, r, X9),
                        "sub": subs_reg(r, r, X9),
                        "and": 0xEA000000 | X9 << 16 | r << 5 | r,
                        "or": 0xAA000000 | X9 << 16 | r << 5 | r}[mn]
                self.emit(word, f"{mn} x{r},x{r},x9 ({ops})")

    def translate_mov(self, ops, comment, code):
        a, b = self.split_ops(ops)
        # Label / generated addresses from code tokens.
        m = re.search(r"@addr64:([A-Za-z_][A-Za-z0-9_]*)", code)
        if m and a in REG:
            label = m.group(1)
            self.align()
            self.out.append(f"@armadrp:{REG[a]}:{label:<34} ; adrp x{REG[a]},{label}")
            self.out.append(f"@armaddlo:{REG[a]}:{label:<33} ; add x{REG[a]},x{REG[a]},#lo12:{label}")
            self.offset += 8
            return
        m = re.search(r"@genaddr64:([A-Za-z_][A-Za-z0-9_]*)", code)
        if m and a in REG:
            self.load_const(REG[a], self.genaddr[m.group(1)],
                            f"{m.group(1)} in generated program")
            return
        m = re.search(r"@len32:([A-Za-z_][A-Za-z0-9_]*),([A-Za-z_][A-Za-z0-9_]*)", code)
        if m and a in REG:
            self.load_const(REG[a], self.len32[(m.group(1), m.group(2))],
                            "runtime length")
            return
        if "{globals_imm64}" in code:
            self.load_const(REG[a], 0x410000, "globals")
            return
        if a.startswith("byte "):
            self.load_const(X9, int(b, 0), ops)
            self.store_mem(a[5:], X9, size=1)
            return
        if a.startswith("qword "):
            self.load_const(X9, int(b, 0), ops)
            self.store_mem(a[6:], X9)
            return
        if a.startswith("["):
            if b == "al":
                self.store_mem(a, REG["rax"], size=1)
            elif b == "dl":
                self.store_mem(a, REG["rdx"], size=1)
            elif b in ("eax", "ecx", "edx"):
                self.store_mem(a, REG[b], size=4)
            else:
                self.store_mem(a, REG[b])
            return
        r = REG[a]
        if a == "al":
            v = self.parse_imm(b, comment)
            self.load_const(X9, v, ops)
            self.emit(0xB3400000 | 7 << 10 | X9 << 5 | r,
                      f"bfi x{r},x9,#0,#8 (mov al,{b})")
            return
        if b in REG:
            if REG[b] != r:
                self.emit(mov_reg(r, REG[b]), f"mov x{r},x{REG[b]} ({ops})")
            return
        if b.startswith("["):
            size = 4 if a in ("eax", "ecx", "edx") else 8
            self.load_mem(r, b, size=size)
            return
        if b in SCALAR:
            self.load_const(r, self.host_addr(SCALAR[b]), ops)
            return
        if b == "globals":
            self.load_const(r, 0x410000, ops)
            return
        if b.startswith("output buffer"):
            extra = 0x1000 if "+0x1000" in b else 0
            self.load_const(r, self.host_addr(0x450000) + extra, ops)
            return
        if b == "image base":
            self.load_const(r, self.target_base, ops)
            return
        v = self.parse_imm(b, comment)
        self.load_const(r, v, ops)


def translate(lines, host_base, target_base, target_code_va,
              genaddr, len32):
    tr = Translator(host_base, target_base, target_code_va, genaddr, len32)
    for line in lines:
        tr.translate_line(line)
    return tr.out
