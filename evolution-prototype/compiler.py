#!/usr/bin/env python3
"""ZandP evolution prototype compiler (Stream C).

Pipeline: lexer -> parser (AST) -> semantic check -> x86-64 assembly
(GNU as syntax) -> system `as` + `ld` -> standalone native ELF, no libc.

This is a prototype host implementation in Python. The programs it
produces are native machine code; the compiler itself is not yet
self-hosted and makes no claim to be.

Core subset: whole (signed 64-bit), truth (yes/no), text literals for
`show`, variables with block scope, functions + recursion (<=6 args),
when/otherwise, repeat while, sweep (for), leave/skip, arithmetic,
comparison, and/or/not, show.
"""
import argparse
import dataclasses
import os
import subprocess
import sys
import tempfile

KEYWORDS = {
    "shape", "takes", "yields", "entry", "hold", "be", "set", "to",
    "show", "when", "otherwise", "repeat", "while", "sweep", "from",
    "through", "upto", "step", "hand", "whole", "truth", "text",
    "yes", "no", "and", "or", "not", "nothing", "leave", "skip",
    "grow", "shrink", "by",
}
TYPES = {"whole", "truth"}


class CompileError(Exception):
    def __init__(self, msg, line=0, col=0):
        super().__init__(f"{line}:{col}: {msg}" if line else msg)
        self.msg, self.line, self.col = msg, line, col


# ---------------- Lexer ----------------
@dataclasses.dataclass
class Tok:
    kind: str          # 'int','text','name','kw','sym','eof'
    value: object
    line: int
    col: int


def lex(src):
    toks, i, line, col, n = [], 0, 1, 1, len(src)

    def adv(k=1):
        nonlocal i, line, col
        for _ in range(k):
            if i < n and src[i] == "\n":
                line, col = line + 1, 1
            else:
                col += 1
            i += 1

    while i < n:
        c = src[i]
        if c in " \t\r\n":
            adv(); continue
        if src.startswith("//", i):
            while i < n and src[i] != "\n":
                adv()
            continue
        sl, sc = line, col
        if c.isdigit():
            j = i
            while i < n and (src[i].isdigit() or src[i] == "_"):
                adv()
            toks.append(Tok("int", int(src[j:i].replace("_", "")), sl, sc)); continue
        if c.isalpha() or c == "_":
            j = i
            while i < n and (src[i].isalnum() or src[i] == "_"):
                adv()
            w = src[j:i]
            toks.append(Tok("kw" if w in KEYWORDS else "name", w, sl, sc)); continue
        if c == '"':
            adv(); out = []
            while True:
                if i >= n or src[i] == "\n":
                    raise CompileError("unterminated text literal", sl, sc)
                if src[i] == '"':
                    adv(); break
                if src[i] == "\\":
                    adv()
                    if i >= n:
                        raise CompileError("unterminated escape", sl, sc)
                    esc = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "0": "\0"}
                    if src[i] not in esc:
                        raise CompileError(f"unknown escape \\{src[i]}", line, col)
                    out.append(esc[src[i]]); adv()
                else:
                    out.append(src[i]); adv()
            toks.append(Tok("text", "".join(out), sl, sc)); continue
        two = src[i:i + 2]
        if two in ("==", "!=", "<=", ">="):
            toks.append(Tok("sym", two, sl, sc)); adv(2); continue
        if c in "{}():,;+-*/%<>":
            toks.append(Tok("sym", c, sl, sc)); adv(); continue
        if c == "=":
            raise CompileError("bare '=' is not used; write 'hold x be ...' "
                               "or 'set x to ...' (comparison is '==')", sl, sc)
        raise CompileError(f"unexpected character {c!r}", sl, sc)
    toks.append(Tok("eof", None, line, col))
    return toks


# ---------------- AST ----------------
@dataclasses.dataclass
class Node:
    line: int = 0
    col: int = 0

@dataclasses.dataclass
class Program(Node):
    funcs: list = dataclasses.field(default_factory=list)
    entry: object = None

@dataclasses.dataclass
class Func(Node):
    name: str = ""
    params: list = dataclasses.field(default_factory=list)  # [(name,type)]
    yields: str = "nothing"
    body: list = dataclasses.field(default_factory=list)
    slots: int = 0

@dataclasses.dataclass
class Hold(Node):
    name: str = ""; typ: object = None; expr: object = None; sym: object = None

@dataclasses.dataclass
class SetVar(Node):
    name: str = ""; expr: object = None; sym: object = None; op: str = "set"

@dataclasses.dataclass
class Show(Node):
    expr: object = None

@dataclasses.dataclass
class When(Node):
    cond: object = None; then: list = dataclasses.field(default_factory=list)
    otherwise: list = dataclasses.field(default_factory=list)

@dataclasses.dataclass
class Repeat(Node):
    cond: object = None; body: list = dataclasses.field(default_factory=list)

@dataclasses.dataclass
class Sweep(Node):
    name: str = ""; start: object = None; end: object = None
    inclusive: bool = True; step: object = None
    body: list = dataclasses.field(default_factory=list); sym: object = None
    end_sym: object = None; step_sym: object = None

@dataclasses.dataclass
class Hand(Node):
    expr: object = None

@dataclasses.dataclass
class Leave(Node):
    pass

@dataclasses.dataclass
class Skip(Node):
    pass

@dataclasses.dataclass
class ExprStmt(Node):
    expr: object = None

@dataclasses.dataclass
class IntLit(Node):
    value: int = 0

@dataclasses.dataclass
class TruthLit(Node):
    value: bool = False

@dataclasses.dataclass
class TextLit(Node):
    value: str = ""

@dataclasses.dataclass
class Var(Node):
    name: str = ""; sym: object = None

@dataclasses.dataclass
class Call(Node):
    name: str = ""; args: list = dataclasses.field(default_factory=list)

@dataclasses.dataclass
class Bin(Node):
    op: str = ""; left: object = None; right: object = None

@dataclasses.dataclass
class Un(Node):
    op: str = ""; expr: object = None


# ---------------- Parser ----------------
class Parser:
    def __init__(self, toks):
        self.toks, self.i = toks, 0

    def peek(self):
        return self.toks[self.i]

    def next(self):
        t = self.toks[self.i]; self.i += 1; return t

    def err(self, msg, tok=None):
        t = tok or self.peek()
        raise CompileError(msg, t.line, t.col)

    def accept(self, value):
        t = self.peek()
        if t.kind in ("kw", "sym") and t.value == value:
            self.i += 1; return t
        return None

    def expect(self, value):
        t = self.accept(value)
        if t is None:
            self.err(f"expected '{value}', found {self.peek().value!r}")
        return t

    def expect_name(self, what="name"):
        t = self.peek()
        if t.kind != "name":
            self.err(f"expected {what}, found {t.value!r}")
        return self.next()

    def parse_program(self):
        prog = Program()
        while self.peek().kind != "eof":
            if self.accept("shape"):
                prog.funcs.append(self.parse_func())
            elif self.peek().value == "entry":
                t = self.next()
                if prog.entry is not None:
                    self.err("only one entry block is allowed", t)
                prog.entry = Func(name="entry", yields="nothing",
                                  body=self.parse_block(), line=t.line, col=t.col)
            else:
                self.err("expected 'shape' or 'entry' at top level")
        if prog.entry is None:
            self.err("program has no entry block")
        return prog

    def parse_type(self, allow_nothing=False):
        t = self.peek()
        if t.value in TYPES or (allow_nothing and t.value == "nothing"):
            return self.next().value
        self.err(f"expected a type (whole/truth{', nothing' if allow_nothing else ''}), "
                 f"found {t.value!r}")

    def parse_func(self):
        name = self.expect_name("function name")
        self.expect("takes"); self.expect("(")
        params = []
        if not self.accept(")"):
            while True:
                p = self.expect_name("parameter name")
                self.expect(":")
                params.append((p.value, self.parse_type()))
                if self.accept(")"):
                    break
                self.expect(",")
        self.expect("yields")
        yields = self.parse_type(allow_nothing=True)
        return Func(name=name.value, params=params, yields=yields,
                    body=self.parse_block(), line=name.line, col=name.col)

    def parse_block(self):
        self.expect("{")
        body = []
        while not self.accept("}"):
            if self.peek().kind == "eof":
                self.err("unterminated block, expected '}'")
            body.append(self.parse_stmt())
        return body

    def parse_stmt(self):
        t = self.peek()
        if self.accept(";"):
            return self.parse_stmt()
        if t.value == "hold":
            self.next(); name = self.expect_name("variable name")
            typ = None
            if self.accept(":"):
                typ = self.parse_type()
            self.expect("be")
            return Hold(name=name.value, typ=typ, expr=self.parse_expr(),
                        line=t.line, col=t.col)
        if t.value in ("set", "grow", "shrink"):
            self.next(); name = self.expect_name("variable name")
            self.expect("to" if t.value == "set" else "by")
            return SetVar(name=name.value, expr=self.parse_expr(), op=t.value,
                          line=t.line, col=t.col)
        if t.value == "show":
            self.next()
            return Show(expr=self.parse_expr(), line=t.line, col=t.col)
        if t.value == "when":
            return self.parse_when()
        if t.value == "repeat":
            self.next(); self.expect("while")
            cond = self.parse_expr()
            return Repeat(cond=cond, body=self.parse_block(), line=t.line, col=t.col)
        if t.value == "sweep":
            self.next(); name = self.expect_name("sweep variable")
            self.expect("from"); start = self.parse_expr()
            if self.accept("through"):
                inclusive = True
            elif self.accept("upto"):
                inclusive = False
            else:
                self.err("expected 'through' (inclusive) or 'upto' (exclusive)")
            end = self.parse_expr()
            step = None
            if self.accept("step"):
                step = self.parse_expr()
            return Sweep(name=name.value, start=start, end=end, inclusive=inclusive,
                         step=step, body=self.parse_block(), line=t.line, col=t.col)
        if t.value == "hand":
            self.next()
            # 'hand' alone (next token starts a statement or ends block)
            nxt = self.peek()
            if nxt.value in ("}", ";") or (nxt.kind == "kw" and nxt.value not in
                                           ("yes", "no", "not")):
                return Hand(expr=None, line=t.line, col=t.col)
            return Hand(expr=self.parse_expr(), line=t.line, col=t.col)
        if t.value == "leave":
            self.next(); return Leave(line=t.line, col=t.col)
        if t.value == "skip":
            self.next(); return Skip(line=t.line, col=t.col)
        if t.kind == "name":
            expr = self.parse_expr()
            return ExprStmt(expr=expr, line=t.line, col=t.col)
        self.err(f"expected a statement, found {t.value!r}")

    def parse_when(self):
        t = self.expect("when")
        cond = self.parse_expr()
        then = self.parse_block()
        otherwise = []
        if self.accept("otherwise"):
            if self.peek().value == "when":
                otherwise = [self.parse_when()]
            else:
                otherwise = self.parse_block()
        return When(cond=cond, then=then, otherwise=otherwise, line=t.line, col=t.col)

    # expressions, lowest to highest precedence
    def parse_expr(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.peek().value == "or":
            t = self.next()
            left = Bin(op="or", left=left, right=self.parse_and(), line=t.line, col=t.col)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.peek().value == "and":
            t = self.next()
            left = Bin(op="and", left=left, right=self.parse_not(), line=t.line, col=t.col)
        return left

    def parse_not(self):
        if self.peek().value == "not":
            t = self.next()
            return Un(op="not", expr=self.parse_not(), line=t.line, col=t.col)
        return self.parse_cmp()

    def parse_cmp(self):
        left = self.parse_add()
        if self.peek().value in ("==", "!=", "<", "<=", ">", ">="):
            t = self.next()
            right = self.parse_add()
            if self.peek().value in ("==", "!=", "<", "<=", ">", ">="):
                self.err("comparisons do not chain; combine with 'and'")
            return Bin(op=t.value, left=left, right=right, line=t.line, col=t.col)
        return left

    def parse_add(self):
        left = self.parse_mul()
        while self.peek().value in ("+", "-"):
            t = self.next()
            left = Bin(op=t.value, left=left, right=self.parse_mul(), line=t.line, col=t.col)
        return left

    def parse_mul(self):
        left = self.parse_unary()
        while self.peek().value in ("*", "/", "%"):
            t = self.next()
            left = Bin(op=t.value, left=left, right=self.parse_unary(), line=t.line, col=t.col)
        return left

    def parse_unary(self):
        if self.peek().value == "-":
            t = self.next()
            return Un(op="-", expr=self.parse_unary(), line=t.line, col=t.col)
        return self.parse_atom()

    def parse_atom(self):
        t = self.next()
        if t.kind == "int":
            if t.value > 2**63 - 1:
                raise CompileError("whole literal out of signed 64-bit range", t.line, t.col)
            return IntLit(value=t.value, line=t.line, col=t.col)
        if t.kind == "text":
            return TextLit(value=t.value, line=t.line, col=t.col)
        if t.value in ("yes", "no"):
            return TruthLit(value=(t.value == "yes"), line=t.line, col=t.col)
        if t.value == "(":
            e = self.parse_expr(); self.expect(")"); return e
        if t.kind == "name":
            if self.accept("("):
                args = []
                if not self.accept(")"):
                    while True:
                        args.append(self.parse_expr())
                        if self.accept(")"):
                            break
                        self.expect(",")
                return Call(name=t.value, args=args, line=t.line, col=t.col)
            return Var(name=t.value, line=t.line, col=t.col)
        raise CompileError(f"expected an expression, found {t.value!r}", t.line, t.col)


# ---------------- Semantic check ----------------
@dataclasses.dataclass
class Sym:
    name: str
    typ: str
    slot: int


class Checker:
    def __init__(self, prog):
        self.prog = prog
        self.funcs = {}
        for f in prog.funcs:
            if f.name in self.funcs or f.name == "entry":
                raise CompileError(f"duplicate shape '{f.name}'", f.line, f.col)
            if len(f.params) > 6:
                raise CompileError(f"shape '{f.name}' has more than 6 parameters "
                                   "(prototype limit)", f.line, f.col)
            names = [p[0] for p in f.params]
            if len(set(names)) != len(names):
                raise CompileError(f"duplicate parameter in '{f.name}'", f.line, f.col)
            self.funcs[f.name] = f

    def check(self):
        for f in self.prog.funcs:
            self.check_func(f)
        self.check_func(self.prog.entry)
        return self.prog

    def check_func(self, f):
        self.cur = f
        self.slot_counter = 0
        self.loop_depth = 0
        self.scopes = [{}]
        for name, typ in f.params:
            self.scopes[0][name] = self.new_sym(name, typ)
        self.check_block(f.body, new_scope=False)
        f.slots = self.slot_counter
        if f.yields != "nothing" and not self.always_hands(f.body):
            raise CompileError(
                f"shape '{f.name}' yields {f.yields} but some path reaches "
                "the end without 'hand'", f.line, f.col)

    def always_hands(self, body):
        return bool(body) and self.stmt_always_hands(body[-1])

    def stmt_always_hands(self, s):
        if isinstance(s, Hand):
            return True
        if isinstance(s, When):
            return (bool(s.otherwise) and self.always_hands(s.then)
                    and self.always_hands(s.otherwise))
        return False

    def new_sym(self, name, typ):
        sym = Sym(name, typ, self.slot_counter)
        self.slot_counter += 1
        return sym

    def lookup(self, name, node):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        raise CompileError(f"unknown name '{name}'", node.line, node.col)

    def check_block(self, body, new_scope=True):
        if new_scope:
            self.scopes.append({})
        for s in body:
            self.check_stmt(s)
        if new_scope:
            self.scopes.pop()

    def need(self, actual, wanted, node, what):
        if actual != wanted:
            raise CompileError(f"{what} needs {wanted}, got {actual}", node.line, node.col)

    def check_stmt(self, s):
        if isinstance(s, Hold):
            typ = self.type_of(s.expr)
            if typ == "text":
                raise CompileError("text values cannot be held yet; "
                                   "show a text literal directly", s.line, s.col)
            if s.typ and s.typ != typ:
                raise CompileError(f"'{s.name}' declared {s.typ} but value is {typ}",
                                   s.line, s.col)
            if s.name in self.scopes[-1]:
                raise CompileError(f"'{s.name}' already held in this block", s.line, s.col)
            s.sym = self.new_sym(s.name, typ)
            self.scopes[-1][s.name] = s.sym
        elif isinstance(s, SetVar):
            s.sym = self.lookup(s.name, s)
            typ = self.type_of(s.expr)
            if s.op in ("grow", "shrink"):
                self.need(s.sym.typ, "whole", s, f"'{s.op}'")
                self.need(typ, "whole", s, f"'{s.op} ... by'")
            else:
                self.need(typ, s.sym.typ, s, f"set '{s.name}'")
        elif isinstance(s, Show):
            typ = self.type_of(s.expr)
            if typ == "nothing":
                raise CompileError("cannot show a shape that yields nothing",
                                   s.line, s.col)
        elif isinstance(s, When):
            self.need(self.type_of(s.cond), "truth", s, "when condition")
            self.check_block(s.then)
            if s.otherwise:
                self.check_block(s.otherwise)
        elif isinstance(s, Repeat):
            self.need(self.type_of(s.cond), "truth", s, "repeat while condition")
            self.loop_depth += 1
            self.check_block(s.body)
            self.loop_depth -= 1
        elif isinstance(s, Sweep):
            self.need(self.type_of(s.start), "whole", s, "sweep start")
            self.need(self.type_of(s.end), "whole", s, "sweep end")
            if s.step is not None:
                self.need(self.type_of(s.step), "whole", s, "sweep step")
            s.sym = self.new_sym(s.name, "whole")
            s.end_sym = self.new_sym("$end", "whole")
            s.step_sym = self.new_sym("$step", "whole")
            self.scopes.append({s.name: s.sym})
            self.loop_depth += 1
            for st in s.body:
                self.check_stmt(st)
            self.loop_depth -= 1
            self.scopes.pop()
        elif isinstance(s, Hand):
            if self.cur.name == "entry":
                raise CompileError("'hand' is not allowed in entry", s.line, s.col)
            if self.cur.yields == "nothing":
                if s.expr is not None:
                    raise CompileError(f"'{self.cur.name}' yields nothing but "
                                       "'hand' gives a value", s.line, s.col)
            else:
                if s.expr is None:
                    raise CompileError(f"'{self.cur.name}' yields {self.cur.yields} "
                                       "but 'hand' gives no value", s.line, s.col)
                self.need(self.type_of(s.expr), self.cur.yields, s, "hand value")
        elif isinstance(s, (Leave, Skip)):
            if self.loop_depth == 0:
                raise CompileError(f"'{type(s).__name__.lower()}' outside a loop",
                                   s.line, s.col)
        elif isinstance(s, ExprStmt):
            if not isinstance(s.expr, Call):
                raise CompileError("a bare expression does nothing; "
                                   "only a shape call may stand alone", s.line, s.col)
            self.type_of(s.expr)
        else:  # pragma: no cover
            raise AssertionError(s)

    def type_of(self, e):
        if isinstance(e, IntLit):
            return "whole"
        if isinstance(e, TruthLit):
            return "truth"
        if isinstance(e, TextLit):
            return "text"
        if isinstance(e, Var):
            e.sym = self.lookup(e.name, e)
            return e.sym.typ
        if isinstance(e, Call):
            f = self.funcs.get(e.name)
            if f is None:
                raise CompileError(f"unknown shape '{e.name}'", e.line, e.col)
            if len(e.args) != len(f.params):
                raise CompileError(f"'{e.name}' takes {len(f.params)} argument(s), "
                                   f"got {len(e.args)}", e.line, e.col)
            for arg, (pname, ptyp) in zip(e.args, f.params):
                self.need(self.type_of(arg), ptyp, arg, f"argument '{pname}'")
            return f.yields
        if isinstance(e, Un):
            typ = self.type_of(e.expr)
            if e.op == "-":
                self.need(typ, "whole", e, "unary '-'")
                return "whole"
            self.need(typ, "truth", e, "'not'")
            return "truth"
        if isinstance(e, Bin):
            lt, rt = self.type_of(e.left), self.type_of(e.right)
            if e.op in ("+", "-", "*", "/", "%"):
                self.need(lt, "whole", e, f"'{e.op}'")
                self.need(rt, "whole", e, f"'{e.op}'")
                return "whole"
            if e.op in ("and", "or"):
                self.need(lt, "truth", e, f"'{e.op}'")
                self.need(rt, "truth", e, f"'{e.op}'")
                return "truth"
            # comparisons
            if lt != rt or lt not in ("whole", "truth"):
                raise CompileError(f"cannot compare {lt} with {rt}", e.line, e.col)
            if lt == "truth" and e.op not in ("==", "!="):
                raise CompileError("truth values only compare with == and !=",
                                   e.line, e.col)
            return "truth"
        raise AssertionError(e)  # pragma: no cover


# ---------------- Code generation (x86-64, GNU as) ----------------
ARG_REGS = ["rdi", "rsi", "rdx", "rcx", "r8", "r9"]


class Codegen:
    def __init__(self, prog):
        self.prog = prog
        self.out = []
        self.strings = []       # (label, bytes)
        self.label_counter = 0
        self.loops = []         # (continue_label, break_label)
        self.cur = None

    def emit(self, s=""):
        self.out.append(s)

    def new_label(self, hint="L"):
        self.label_counter += 1
        return f".L{hint}{self.label_counter}"

    def slot(self, sym):
        return f"-{8 * (sym.slot + 1)}(%rbp)"

    def generate(self):
        self.emit("\t.text")
        self.emit("\t.globl _start")
        self.emit("_start:")
        self.emit("\tcall z_entry")
        self.emit("\tmov $60, %rax")       # exit(0)
        self.emit("\txor %rdi, %rdi")
        self.emit("\tsyscall")
        for f in self.prog.funcs:
            self.gen_func(f, f"z_{f.name}")
        self.gen_func(self.prog.entry, "z_entry")
        self.gen_runtime()
        if self.strings:
            self.emit("\t.section .rodata")
            for label, data in self.strings:
                self.emit(f"{label}:")
                self.emit("\t.byte " + ",".join(str(b) for b in data))
        return "\n".join(self.out) + "\n"

    def gen_func(self, f, label):
        self.cur = f
        frame = (f.slots * 8 + 15) & ~15
        self.emit(f"{label}:")
        self.emit("\tpush %rbp")
        self.emit("\tmov %rsp, %rbp")
        if frame:
            self.emit(f"\tsub ${frame}, %rsp")
        for idx, (name, _typ) in enumerate(f.params):
            # params occupy slots 0..n-1 (assigned first by checker)
            self.emit(f"\tmov %{ARG_REGS[idx]}, -{8 * (idx + 1)}(%rbp)")
        self.ret_label = self.new_label("ret")
        for s in f.body:
            self.gen_stmt(s)
        self.emit("\txor %rax, %rax")      # fallthrough (yields nothing)
        self.emit(f"{self.ret_label}:")
        self.emit("\tmov %rbp, %rsp")
        self.emit("\tpop %rbp")
        self.emit("\tret")

    def gen_block(self, body):
        for s in body:
            self.gen_stmt(s)

    def gen_stmt(self, s):
        if isinstance(s, Hold):
            self.gen_expr(s.expr)
            self.emit(f"\tmov %rax, {self.slot(s.sym)}")
        elif isinstance(s, SetVar):
            self.gen_expr(s.expr)
            if s.op == "set":
                self.emit(f"\tmov %rax, {self.slot(s.sym)}")
            elif s.op == "grow":
                self.emit(f"\tadd %rax, {self.slot(s.sym)}")
            else:
                self.emit(f"\tsub %rax, {self.slot(s.sym)}")
        elif isinstance(s, Show):
            self.gen_show(s.expr)
        elif isinstance(s, When):
            else_l, end_l = self.new_label("else"), self.new_label("end")
            self.gen_expr(s.cond)
            self.emit("\ttest %rax, %rax")
            self.emit(f"\tje {else_l}")
            self.gen_block(s.then)
            self.emit(f"\tjmp {end_l}")
            self.emit(f"{else_l}:")
            self.gen_block(s.otherwise)
            self.emit(f"{end_l}:")
        elif isinstance(s, Repeat):
            top, end = self.new_label("while"), self.new_label("done")
            self.emit(f"{top}:")
            self.gen_expr(s.cond)
            self.emit("\ttest %rax, %rax")
            self.emit(f"\tje {end}")
            self.loops.append((top, end))
            self.gen_block(s.body)
            self.loops.pop()
            self.emit(f"\tjmp {top}")
            self.emit(f"{end}:")
        elif isinstance(s, Sweep):
            top, cont, end = (self.new_label("sweep"), self.new_label("step"),
                              self.new_label("done"))
            self.gen_expr(s.start)
            self.emit(f"\tmov %rax, {self.slot(s.sym)}")
            self.gen_expr(s.end)
            self.emit(f"\tmov %rax, {self.slot(s.end_sym)}")
            if s.step is not None:
                self.gen_expr(s.step)
            else:
                self.emit("\tmov $1, %rax")
            self.emit(f"\tmov %rax, {self.slot(s.step_sym)}")
            self.emit(f"{top}:")
            self.emit(f"\tmov {self.slot(s.sym)}, %rax")
            self.emit(f"\tcmp {self.slot(s.end_sym)}, %rax")
            # ascending sweep: through = stop when var > end; upto = var >= end
            self.emit(f"\t{'jg' if s.inclusive else 'jge'} {end}")
            self.loops.append((cont, end))
            self.gen_block(s.body)
            self.loops.pop()
            self.emit(f"{cont}:")
            self.emit(f"\tmov {self.slot(s.step_sym)}, %rax")
            self.emit(f"\tadd %rax, {self.slot(s.sym)}")
            self.emit(f"\tjmp {top}")
            self.emit(f"{end}:")
        elif isinstance(s, Hand):
            if s.expr is not None:
                self.gen_expr(s.expr)
            self.emit(f"\tjmp {self.ret_label}")
        elif isinstance(s, Leave):
            self.emit(f"\tjmp {self.loops[-1][1]}")
        elif isinstance(s, Skip):
            self.emit(f"\tjmp {self.loops[-1][0]}")
        elif isinstance(s, ExprStmt):
            self.gen_expr(s.expr)
        else:  # pragma: no cover
            raise AssertionError(s)

    def gen_show(self, e):
        # type was checked; re-derive cheaply for literals/vars/calls
        if isinstance(e, TextLit):
            label = self.new_label("str")
            data = (e.value + "\n").encode()
            self.strings.append((label, data))
            self.emit(f"\tlea {label}(%rip), %rsi")
            self.emit(f"\tmov ${len(data)}, %rdx")
            self.emit("\tcall __write")
            return
        typ = self.static_type(e)
        self.gen_expr(e)
        if typ == "truth":
            yes_l, end_l = self.new_label("yes"), self.new_label("shown")
            self.emit("\ttest %rax, %rax")
            self.emit(f"\tjne {yes_l}")
            self.emit("\tlea .Lno(%rip), %rsi")
            self.emit("\tmov $3, %rdx")
            self.emit("\tcall __write")
            self.emit(f"\tjmp {end_l}")
            self.emit(f"{yes_l}:")
            self.emit("\tlea .Lyes(%rip), %rsi")
            self.emit("\tmov $4, %rdx")
            self.emit("\tcall __write")
            self.emit(f"{end_l}:")
        else:
            self.emit("\tmov %rax, %rdi")
            self.emit("\tcall __show_whole")

    def static_type(self, e):
        if isinstance(e, (IntLit,)):
            return "whole"
        if isinstance(e, TruthLit):
            return "truth"
        if isinstance(e, Var):
            return e.sym.typ
        if isinstance(e, Call):
            for f in self.prog.funcs:
                if f.name == e.name:
                    return f.yields
        if isinstance(e, Un):
            return "whole" if e.op == "-" else "truth"
        if isinstance(e, Bin):
            return "whole" if e.op in ("+", "-", "*", "/", "%") else "truth"
        return "whole"

    def gen_expr(self, e):
        if isinstance(e, IntLit):
            self.emit(f"\tmov ${e.value}, %rax")
        elif isinstance(e, TruthLit):
            self.emit(f"\tmov ${1 if e.value else 0}, %rax")
        elif isinstance(e, Var):
            self.emit(f"\tmov {self.slot(e.sym)}, %rax")
        elif isinstance(e, Call):
            for arg in e.args:
                self.gen_expr(arg)
                self.emit("\tpush %rax")
            for idx in reversed(range(len(e.args))):
                self.emit(f"\tpop %{ARG_REGS[idx]}")
            self.emit(f"\tcall z_{e.name}")
        elif isinstance(e, Un):
            self.gen_expr(e.expr)
            if e.op == "-":
                self.emit("\tneg %rax")
            else:
                self.emit("\ttest %rax, %rax")
                self.emit("\tsete %al")
                self.emit("\tmovzbq %al, %rax")
        elif isinstance(e, Bin) and e.op in ("and", "or"):
            # short-circuit
            end = self.new_label("logic")
            self.gen_expr(e.left)
            self.emit("\ttest %rax, %rax")
            self.emit(f"\t{'je' if e.op == 'and' else 'jne'} {end}")
            self.gen_expr(e.right)
            self.emit(f"{end}:")
            self.emit("\ttest %rax, %rax")
            self.emit("\tsetne %al")
            self.emit("\tmovzbq %al, %rax")
        elif isinstance(e, Bin):
            self.gen_expr(e.left)
            self.emit("\tpush %rax")
            self.gen_expr(e.right)
            self.emit("\tmov %rax, %rcx")
            self.emit("\tpop %rax")
            if e.op == "+":
                self.emit("\tadd %rcx, %rax")
            elif e.op == "-":
                self.emit("\tsub %rcx, %rax")
            elif e.op == "*":
                self.emit("\timul %rcx, %rax")
            elif e.op in ("/", "%"):
                self.emit("\tcqo")
                self.emit("\tidiv %rcx")   # quotient rax, remainder rdx
                if e.op == "%":
                    self.emit("\tmov %rdx, %rax")
            else:
                cc = {"==": "e", "!=": "ne", "<": "l", "<=": "le",
                      ">": "g", ">=": "ge"}[e.op]
                self.emit("\tcmp %rcx, %rax")
                self.emit(f"\tset{cc} %al")
                self.emit("\tmovzbq %al, %rax")
        else:  # pragma: no cover - text handled in show
            raise AssertionError(e)

    def gen_runtime(self):
        # __write: rsi=ptr, rdx=len -> write(1, ptr, len)
        self.emit("__write:")
        self.emit("\tmov $1, %rax")
        self.emit("\tmov $1, %rdi")
        self.emit("\tsyscall")
        self.emit("\tret")
        # __show_whole: rdi = signed 64-bit; prints decimal + newline.
        # Magnitude handled unsigned so -9223372036854775808 works.
        self.emit("__show_whole:")
        self.emit("\tpush %rbx")
        self.emit("\tsub $40, %rsp")
        self.emit("\tmov %rdi, %rax")
        self.emit("\tlea 39(%rsp), %rbx")       # build backwards from end
        self.emit("\tmovb $10, (%rbx)")         # newline
        self.emit("\txor %r8, %r8")             # negative flag
        self.emit("\ttest %rax, %rax")
        self.emit("\tjns .Lpos")
        self.emit("\tmov $1, %r8")
        self.emit("\tneg %rax")
        self.emit(".Lpos:")
        self.emit("\tmov $10, %rcx")
        self.emit(".Ldigit:")
        self.emit("\txor %rdx, %rdx")
        self.emit("\tdiv %rcx")                 # unsigned: rax=quot, rdx=rem
        self.emit("\tadd $48, %dl")
        self.emit("\tdec %rbx")
        self.emit("\tmov %dl, (%rbx)")
        self.emit("\ttest %rax, %rax")
        self.emit("\tjne .Ldigit")
        self.emit("\ttest %r8, %r8")
        self.emit("\tje .Lprint")
        self.emit("\tdec %rbx")
        self.emit("\tmovb $45, (%rbx)")         # '-'
        self.emit(".Lprint:")
        self.emit("\tlea 40(%rsp), %rdx")
        self.emit("\tsub %rbx, %rdx")           # length
        self.emit("\tmov %rbx, %rsi")
        self.emit("\tcall __write")
        self.emit("\tadd $40, %rsp")
        self.emit("\tpop %rbx")
        self.emit("\tret")
        self.strings.append((".Lyes", b"yes\n"))
        self.strings.append((".Lno", b"no\n"))


# ---------------- Driver ----------------
def compile_source(src):
    """Return assembly text. Raises CompileError."""
    prog = Parser(lex(src)).parse_program()
    Checker(prog).check()
    return Codegen(prog).generate()


def build(src, out_path, emit_asm=None):
    asm = compile_source(src)
    if emit_asm:
        with open(emit_asm, "w") as fh:
            fh.write(asm)
    with tempfile.TemporaryDirectory() as td:
        asm_path = os.path.join(td, "prog.s")
        obj_path = os.path.join(td, "prog.o")
        with open(asm_path, "w") as fh:
            fh.write(asm)
        subprocess.run(["as", "-o", obj_path, asm_path], check=True)
        subprocess.run(["ld", "-o", out_path, obj_path], check=True)
    os.chmod(out_path, 0o755)
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(prog="zandp-evo",
                                 description="ZandP evolution prototype compiler")
    ap.add_argument("source", help="source file (.zpe)")
    ap.add_argument("-o", "--output", default="a.out")
    ap.add_argument("--emit-asm", metavar="FILE")
    args = ap.parse_args(argv)
    with open(args.source) as fh:
        src = fh.read()
    try:
        build(src, args.output, args.emit_asm)
    except CompileError as e:
        print(f"{args.source}:{e}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as e:
        print(f"assembler/linker failed: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
