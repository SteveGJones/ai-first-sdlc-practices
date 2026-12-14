# Feature Proposal: surface .kb-index-ignore warnings in every library_files caller

**Proposal Number:** 246
**Status:** In Progress
**Author:** JWI
**Created:** 2026-12-14
**Target Branch:** `fix/kb-ignore-warnings-246`
**Tracking Issue:** #246
**Plugin:** `sdlc-knowledge-base`

---

## Problem Statement

Follow-up to #242. Rejected, wrong-case or unmatched `.kb-index-ignore`
entries were reported only by the shelf-index rebuild. `confidence.py`,
`kb_config.py` and `kb_lint_fix.py` called `discover_library_files()` without
a warnings list, so the same bad entry was silently dropped there. Because
`kb_lint_fix` writes frontmatter to every file it discovers, a dropped entry
could let `--auto-fix` rewrite a vendored dump with no signal. #246 also lists
three dead items left over from #242.

## Motivation

The user should hear about a bad ignore entry from every command that honours
the ignore file, especially the one that writes files.

## Proposed Solution

1. `discover_library_files()` gains an optional `warnings` list that it passes
   to `load_exclusions()`.
2. `check_confidence_compliance()` and `check_layer_compliance()` accept the
   list; `FixResult` gains a `warnings` field. Each CLI `main()` prints the
   warnings to stderr.
3. The `kb-lint` skill snippets (Step -1 auto-fix and the Step 0 layer and
   confidence checks) print the warnings too, since they call the functions
   directly rather than through `main()`. Root `skills/` source and the plugin
   copy are kept in sync.
4. Remove the `_discover_library_files` wrapper, the unused `suffix` parameter
   of `_format_buckets`, and `is_library_file` with its helper.

## Success Criteria

- A bad `.kb-index-ignore` entry produces a warning from the confidence,
  kb-config and kb-lint `--auto-fix` paths.
- `--auto-fix` does not modify files covered by a valid ignore entry.
- The three dead items are gone; tests and `check-plugin-packaging.py` pass.

## Out of Scope

- Failing `--auto-fix` outright when an ignore entry is rejected.
