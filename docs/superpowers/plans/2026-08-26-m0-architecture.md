# M0 Repository and Architecture Documentation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Establish the versioned, testable architectural contract that gates all V1 implementation.

**Architecture:** Initialize a local Git repository without altering the two supplied specifications. Add nine normative documents that define inward dependencies, canonical-file storage, rebuildable SQLite projections, memory curation, capability evidence, runtime selection, milestone gates, and executable acceptance criteria.

**Tech Stack:** Git and Markdown; PowerShell supplies the M0 document-contract verification.

---

### Task 1: Establish repository baseline

**Files:**
- Preserve: `second_brain_master_spec.md`
- Preserve: `second_brain_codex_prompt.md`

- [x] **Step 1: Inspect the directory and Git state**

Run: `git rev-parse --show-toplevel; Get-ChildItem -Force`

Expected: Git initially reports no repository; both supplied Markdown files exist.

- [x] **Step 2: Initialize the repository**

Run: `git init -b main`

Expected: an empty repository on `main`, with both supplied files untracked and unchanged.

### Task 2: Write the normative design set

**Files:**
- Create: `docs/CONSTITUTION.md`
- Create: `docs/MASTER_SPEC.md`
- Create: `docs/ARCHITECTURE.md`
- Create: `docs/DATA_MODEL.md`
- Create: `docs/MEMORY_POLICY.md`
- Create: `docs/CAPABILITY_MODEL.md`
- Create: `docs/RUNTIME.md`
- Create: `docs/V1_PLAN.md`
- Create: `docs/ACCEPTANCE_TESTS.md`
- Create: `docs/superpowers/specs/2026-08-26-personal-second-brain-v1-design.md`

- [x] **Step 1: Define constitutional vetoes and review triggers**

Record Agent neutrality, canonical files, Obsidian independence, distinct core concepts, staging, error immunity, evidence-based capabilities, bounded context, honest state, audit/recovery, modular-monolith scope, privacy, the 14-check review cadence, and the decisive DoD test.

- [x] **Step 2: Define architecture, data, policy, runtime, and V1 boundaries**

Record exact module dependencies, canonical paths, common object envelope, curation decisions, capability maturity evidence, relevance scoring, adapter-neutral handoff, milestones, and acceptance mappings.

### Task 3: Verify, review, and commit M0

**Files:**
- Create: `docs/architecture-reviews/M0.md`
- Modify: `docs/superpowers/plans/2026-08-26-m0-architecture.md`

- [x] **Step 1: Run the document contract check**

Run a PowerShell assertion that all nine required files exist and that `CONSTITUTION.md`, `ARCHITECTURE.md`, and `ACCEPTANCE_TESTS.md` contain the constitutional and golden-flow terms.

Expected: `M0_DOCUMENT_CONTRACT=PASS` and exit code 0.

- [x] **Step 2: Perform the mandatory 14-point direction check**

Write `docs/architecture-reviews/M0.md` with current stage, summary, all checks marked `符合`, `部分符合`, or `不符合`, risks, corrections, V1 gaps, and M1 scope/tests/risks. Architecture-only items that are not implemented must be `部分符合`, never represented as complete.

- [x] **Step 3: Review scope and commit**

Run: `git diff --check; git status --short; git diff --stat`

Expected: only the supplied specifications and M0 documents are included; no implementation files exist.

Run: `git add second_brain_master_spec.md second_brain_codex_prompt.md docs && git commit -m "docs: establish second brain architecture"`

Expected: one M0 commit on `main`.
