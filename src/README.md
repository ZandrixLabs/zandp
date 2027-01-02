# How the compiler is built

Everything under `src/` is hand-encoded machine code listings, plus
generated files clearly separated from them.

- `core/` — the stage-0 compiler itself. `stage0-listing.txt` is the
  source: every instruction as hex bytes with the mnemonic in a
  comment. `stage0.hex` is the same bytes without comments.
  `tools/resolve_labels.py` turns the listing into the hex file; it
  computes label offsets and jump displacements, nothing more. It does
  not encode instructions.
- `fragments/` — hand-encoded per-OS pieces, named
  `<kind>-<os>-<arch>.txt`: executable headers (`header-elf-x86_64`,
  `header-pe-arm64`, `header-macho-arm64`, ...), generated-program
  runtimes, host I/O shims for Windows and ARM64, and the ARM64
  templates and emit helpers.
- `stage1/` — the compiler rewritten in ZandP itself:
  `stage1.zp` is lexer, parser, and code generation for the
  whole language in one file; it reads a `.zp` source file
  and prints an S-expression tree from its flat node table,
  or with a second argument emits a Linux x86-64 ELF. It
  copies the stage-0 runtime out of its own executable, so
  the runtime offsets in the source must be regenerated
  when that runtime changes. Compiled by stage-0 it is
  102,395 bytes; it compiles itself, and the result compiles
  the same source to a byte-identical binary. Linux x86-64
  only for now.
- `generated/` — output of `tools/make_variants.py`: the listing and
  hex for each of the six native compiler variants
  (`zandp-<os>-<arch>`). Checked in so anyone can read exactly what
  shipped, but never edited by hand. Regenerate instead.

To rebuild everything:

    python3 tools/resolve_labels.py
    python3 tools/make_variants.py

That writes the six compiler binaries to `dist/` (gitignored; they ship
as release assets). The 0.2.0 core compiler is 4,886 bytes; on the
development branch the core is 17,727 bytes after the 0.3.0 control
flow, the 0.4.0 text, integer-list, dictionary, and input
increments, the 0.5.0 increments `exit(code)` and
`file_exists(path)`, the unreleased self-hosting builtins
`read_file`, `write_file`, `write_bytes`, and `args`, and the
unreleased `--help`/`--version` command line with the `abs`,
`min`, `max`, `upper`, `lower`, `strip`, `split`, `replace`,
`sort`, `contains`, `keys`, and `values` builtins. It does not change
unless the core listing changes on purpose.

The long version, including what mechanical help was used and what
was verified where, is in `docs/stage0-internals.md`.
