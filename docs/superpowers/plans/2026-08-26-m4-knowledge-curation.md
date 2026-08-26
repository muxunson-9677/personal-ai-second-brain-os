# M4 Knowledge Matching and Curation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Match staged candidates against existing Knowledge and apply explicit, journaled Curator decisions without mechanical duplication.

**Architecture:** Neutral curation models expose match score/reasons and six decisions. KnowledgeMatcher uses title, keywords, metadata/text overlap. CurationService changes canonical Knowledge only for PROMOTE/MERGE/UPDATE through the audited repository, archives resolved candidates, and retains KEEP/ASK_USER candidates.

---

### Task 1: Matching and decisions

- [x] Write RED tests for normalized title, keyword/text overlap, deterministic ranking, and all six decision values.
- [x] Implement curation domain records and matcher; ambiguous results recommend ASK_USER, exact content recommends MERGE, no match recommends PROMOTE.

### Task 2: Audited curation and knowledge history

- [x] Write RED integration tests: promote first candidate, merge related second source into one Knowledge lineage, update content, flag conflict, view history, rollback.
- [x] Write RED tests for REJECT/MERGE/UPDATE/KEEP/PROMOTE/ASK_USER journal behavior and staging resolution rules.
- [x] Implement CurationService and staging decision journal; verify canonical changes only through audited repository.

### Task 3: Review and commit

- [x] Run full tests/coverage, no-mechanical-duplicate Golden A slice, dependency, staged/canonical, and diff gates.
- [x] Perform the mandatory 14-point direction check.
- [x] Commit with `feat: add knowledge matching and curation`.
