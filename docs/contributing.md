---
title: Contributing
---

# Contributing

ZandP is young, and help is welcome — bug reports especially. If a
program compiles to the wrong thing, or the compiler accepts something
it shouldn't, please open an issue with the smallest program that shows
it.

A few things to know before sending changes:

- The stage-0 compiler's source is the hand-encoded listing in
  `src/stage0-listing.txt`. Changes to the compiler mean editing that
  listing by hand and regenerating `src/stage0.hex` with
  `tools/resolve_labels.py`. No assembler, no C — that's the point of
  stage-0, and [the internals page](stage0-internals.md) explains the
  rules we hold ourselves to.
- Run the tests before and after: `tests/run_tests.sh ./zandp`. All 31
  should pass, and new behavior should come with a new test.
- Documentation lives in `docs/` and is built with MkDocs Material,
  the same setup as llmforge. Preview it locally with `mkdocs serve`
  after `pip install mkdocs mkdocs-material pymdown-extensions`.
