# Feature Proposal: kb-ingest-bulk hardening from an 887-document run

**Proposal Number:** 213
**Status:** In Progress
**Author:** JWI
**Created:** 2026-12-14
**Target Branch:** `fix/kb-ingest-bulk-hardening-213`
**Tracking Issue:** #213
**Plugin:** `sdlc-knowledge-base`

---

## Problem Statement

An 887-document `kb-ingest-bulk` run surfaced three problems. Targets over
`--size-threshold` are moved to `oversized` and skipped, so their findings
never reach the library, and the run summary only lists them quietly.
Extractors mint a new topic slug per source, which fragmented one library
from 43 to 251 files. Large corpora need a documented wave-and-resume recipe.

## Motivation

A silent drop of findings is data loss. Topic fragmentation needed a manual
consolidation pass. Both are cheap to reduce at the source.

## Proposed Solution

1. `summarize_run()` puts a top-level `WARNING:` line first when any target
   is oversized.
2. `RouteResult.oversized_extracts` keeps the extracts behind each oversized
   target, and `chunk_extracts_for_target()` splits them into chunks within
   the size threshold (an extract larger than the threshold gets its own
   chunk), so they can be reduced in sequential passes instead of dropped.
3. `ExtractDispatchRequest.existing_files` lists the library's current files
   in the extractor prompt. The skill computes the list before the map phase
   and passes it, so extractors prefer existing files over new slugs.
4. The skill documents the wave-resume recipe, oversized chunking and the
   namespaced `sdlc-knowledge-base:agent-knowledge-updater` agent type.

## Success Criteria

- An oversized target produces a first-line `WARNING:` in the run summary.
- Chunking an oversized target's extracts loses or reorders nothing.
- The extract prompt lists existing library files when given them.
- Tests pass on Python 3.9 and 3.11-3.13.

## Out of Scope

- Reducing oversized targets automatically inside the skill procedure.
- A post-run synonym consolidation pass.
