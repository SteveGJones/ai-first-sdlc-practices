# Feature Proposal: non-mutating pre-push gate that passes on main

**Proposal Number:** 244
**Status:** In Progress
**Author:** JWI
**Created:** 2026-12-14
**Target Branch:** `fix/pre-push-non-mutating-244`
**Tracking Issue:** #244

---

## Problem Statement

`python tools/validation/local-validation.py --pre-push` ran auto-fixing
pre-commit hooks that rewrote unrelated tracked files, including files under
`research/poker-capstone/`, which must stay byte-identical. Only flake8
excluded the recorded runs; nothing excluded the broken-variants corpus. The
gate also failed on main: 42 shebang files were not executable and flake8
reported about 17 findings.

## Motivation

A pre-push gate must be safe to run (no side effects) and green on a clean
main, or it cannot be trusted or required.

## Proposed Solution

1. Top-level `exclude` in `.pre-commit-config.yaml` for
   `research/poker-capstone/runs/` and `research/poker-capstone/broken-variants/`,
   applied to every hook.
2. `check_pre_commit_hooks()` runs in check-only mode by default: the
   mutating hooks (`trailing-whitespace`, `end-of-file-fixer`,
   `pretty-format-json`, `black`) are added to `SKIP`.
3. Set mode 100755 on the 42 shebang files and fix the flake8 findings
   (late imports are hoisted rather than marked `noqa: E402`, keeping the
   technical-debt suppression count within budget).
4. Regression tests: the exclude matches both corpora's tracked files, the
   pre-push hook run is non-mutating, and every tracked shebang file outside
   the corpora is executable.

## Success Criteria

- `--pre-push` on a clean checkout leaves `git status` clean.
- No file under either corpus is touched by any hook.
- `--pre-push` passes on main with no findings.
- A non-executable shebang file fails the test suite.

## Out of Scope

- Reporting what the skipped formatting hooks would change (a diff-only mode).
- Reformatting the files those hooks would currently rewrite.
