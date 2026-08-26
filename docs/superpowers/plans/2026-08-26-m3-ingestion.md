# M3 Recoverable Ingestion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Capture immutable Raw, deduplicate Source manifests, parse supported inputs, persist retryable Jobs, and write deterministic Knowledge candidates only to Staging.

**Architecture:** Core defines parser, RawStore, StagingStore, and URLFetcher ports plus an IngestionService. Filesystem adapters preserve bytes by SHA-256; parsers return neutral ParsedDocument. Canonical repositories persist Source/Job first, while candidates remain outside canonical Knowledge until M4 Curator.

**Tech Stack:** Python 3.12, Pydantic, PyYAML, pypdf, pytest.

---

### Task 1: Define ingestion ports and file adapters with TDD

- [x] Add pypdf and sync the lock.
- [x] Write RED tests for ParsedDocument, parser lookup, immutable Raw fingerprint paths, same-content dedup, and safe filenames.
- [x] Implement `core/ports/ingestion.py`, `adapters/storage/raw.py`, and parser registry/text/Markdown/PDF adapters; verify GREEN.

### Task 2: Implement file ingestion and failure recovery with TDD

- [x] Write RED integration test: ingest Markdown twice → one Raw, one Source, one staged candidate, searchable Source; duplicate result points to existing IDs.
- [x] Write RED test: parser failure → Raw and Source retained, failed/retryable Job with redacted error; retry resumes and completes.
- [x] Implement IngestionService with canonical Source/Job first, stage transitions, Source processing versions, explicit result, and StagingStore. Never create canonical Knowledge in M3.

### Task 3: Add folder, Git, URL-interface, and PDF coverage

- [x] Write RED tests for deterministic folder manifest, Git tree plus README metadata, injected URLFetcher capture, unconfigured URL state, and basic PDF parsing.
- [x] Implement folder/Git manifest builders and URL ingestion through a port; no implicit internet access or complex code semantic indexing.
- [x] Verify supported formats, dedup across paths by bytes/fingerprint, and full regression GREEN.

### Task 4: Review, direction-check, and commit M3

- [x] Run compile, dependency, full tests/coverage, secret/error redaction, staged-only candidate, and diff gates.
- [x] Perform the mandatory 14-point direction check; correct any direct auto-generated Canonical Knowledge write before continuing.
- [x] Commit with `feat: add recoverable ingestion pipeline` and leave the worktree clean.
