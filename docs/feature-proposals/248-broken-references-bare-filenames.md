# Feature Proposal: check-broken-references flags only real Markdown links

**Proposal Number:** 248
**Status:** In Progress
**Author:** JWI
**Created:** 2026-12-14
**Target Branch:** `fix/broken-references-bare-filenames-248`
**Tracking Issue:** #248

---

## Problem Statement

`tools/validation/check-broken-references.py` reported about 1,200 "broken
references" in about 310 files. Most were bare filenames in prose, inline code
spans, Python docstrings and string literals, and test fixtures (`log.md`,
`one.md`, `vendor/own.md`, `security-team.yaml`). Real breakage was hidden in
the noise.

## Motivation

A validator that is mostly noise is not run or not read. Limiting it to
explicit links makes every remaining finding actionable.

## Proposed Solution

1. Extract references only from Markdown files, and only from explicit links
   `[text](target)` outside fenced code blocks and inline code spans. Strip
   `#anchor` fragments and optional link titles.
2. Scan only `.md` files, since nothing else yields references any more.
3. Skip `tests/` (fixtures) and the verbatim research corpora
   (`research/poker-capstone/runs`, `research/poker-capstone/broken-variants`).
   The rest of `research/` stays checked.
4. Unit tests: a deliberately broken link is reported; bare filenames, code
   spans and Python strings are ignored.

## Success Criteria

- A deliberately broken Markdown link is still reported (and fails `--strict`).
- The repository checkout reports no false positives from bare filenames.
- The new tests pass on Python 3.9 and 3.11-3.13.

## Out of Scope

- Checking backtick path references such as `tools/x.py` in prose.
- Root-relative (`/docs/...`) or URL-encoded link targets.
