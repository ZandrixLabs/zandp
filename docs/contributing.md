---
title: Contributing
---

# Contributing

Help is welcome. Bug reports most of all — if a program compiles to
the wrong thing, or the compiler accepts something it shouldn't, open
an issue with the smallest program that shows it. Small repros get
fixed fastest.

Before sending changes, a few ground rules we actually enforce:

- The compiler's source is the hand-encoded listing in
  `src/core/stage0-listing.txt`, plus the per-OS fragments in
  `src/fragments/`. Changes mean editing those listings by hand and
  regenerating with `tools/resolve_labels.py` /
  `tools/make_variants.py`. No assembler, no C. That's the point of
  stage-0, and the [internals page](stage0-internals.md) explains the
  rules we hold ourselves to.
- Branch off `dev` and open pull requests against `dev`. `main`
  holds the latest released compiler and only changes at a
  release; `dev` is the version in development.
- Tests before and after: `tests/run_tests.sh ./zandp`, all 139
  passing, plus `tests/run_variants_tests.sh` if you touched a variant.
  New behavior comes with a new test.
- Be straight about verification. If you tested under Wine or qemu,
  say Wine or qemu. If macOS code hasn't run on a Mac, it hasn't.
  We'd rather merge an honest "unverified" than a confident guess.
- Docs live in `docs/`, MkDocs Material, same setup as llmforge.
  Preview with `mkdocs serve` after
  `pip install mkdocs mkdocs-material pymdown-extensions`.
