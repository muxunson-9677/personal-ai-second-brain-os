# M2 Rebuildable SQLite and FTS Projection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a disposable SQLite/FTS5 projection that can be rebuilt from canonical objects, searched, and checked for drift without becoming a second source of truth.

**Architecture:** A neutral index port defines projection/search/consistency contracts. The SQLite adapter stores object metadata, extracted relations, and FTS text. A repository decorator performs canonical mutation first and reports projection failure as recoverable inconsistency.

**Tech Stack:** Python 3.12, SQLAlchemy 2 Core, SQLite FTS5, pytest.

---

### Task 1: Add SQLAlchemy and neutral index contracts

**Files:**
- Modify: `pyproject.toml`
- Modify: `uv.lock`
- Create: `tests/unit/ports/test_index_contract.py`
- Create: `core/ports/index.py`

- [x] Add SQLAlchemy 2 and sync the Python 3.12 environment.
- [x] Write RED tests for `SearchHit`, `IndexIssue`, `IndexProjection`, and issue kinds `missing`, `stale`, `orphan`, and `fts_missing`.
- [x] Implement only domain-neutral value types and the projection protocol; verify focused GREEN.

### Task 2: Build disposable schema and rebuild behavior with TDD

**Files:**
- Create: `tests/integration/test_sqlite_projection.py`
- Create: `adapters/index/__init__.py`
- Create: `adapters/index/sqlite.py`

- [x] Write RED tests that project Source/Knowledge/Task/Job, delete the database, rebuild from canonical objects, and recover the same IDs/versions/hashes.
- [x] Implement SQLAlchemy metadata for `object_index` and `relation_index`, create FTS5 with explicit SQL, and make `rebuild(items)` replace only projection state.
- [x] Verify the canonical YAML hashes do not change during project/rebuild.

### Task 3: Implement FTS search and relevance-safe metadata with TDD

**Files:**
- Modify: `tests/integration/test_sqlite_projection.py`
- Modify: `adapters/index/sqlite.py`

- [x] Write RED tests for Unicode search, object-type/project filters, real titles/snippets, empty query rejection, and limit bounds.
- [x] Implement parameterized FTS5 `MATCH`, BM25 ordering, neutral `SearchHit`, and deterministic metadata extraction.
- [x] Verify focused GREEN and no SQL from user input is interpolated.

### Task 4: Detect drift and preserve canonical truth on projection failure

**Files:**
- Create: `tests/integration/test_projected_repository.py`
- Create: `adapters/index/projected_repository.py`
- Modify: `adapters/index/sqlite.py`

- [x] Write RED tests for missing/stale/orphan/FTS findings and clean consistency after rebuild.
- [x] Write RED tests proving a projection exception occurs after the canonical YAML and Audit succeeded, is reported as `ProjectionUpdateError`, and is repairable by rebuild.
- [x] Implement consistency checks and the repository decorator; verify focused and full GREEN.

### Task 5: Review, direction-check, and commit M2

**Files:**
- Create: `docs/architecture-reviews/M2.md`
- Modify: `docs/superpowers/plans/2026-08-26-m2-sqlite-projection.md`

- [x] Run dependency direction, compile, full pytest, coverage, FTS5 availability, lock, and staged diff gates.
- [x] Perform the mandatory 14-point direction check, correcting any Files-Are-Canonical deviation first.
- [x] Commit with `feat: add rebuildable search projection` and leave the worktree clean.
