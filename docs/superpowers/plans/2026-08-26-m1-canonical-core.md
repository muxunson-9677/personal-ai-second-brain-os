# M1 Canonical Core Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement typed V1 domain schemas, stable IDs, repository ports, canonical YAML persistence, immutable version history, rollback, and append-only Audit.

**Architecture:** Domain models remain independent from storage and frameworks. A typed `YamlFileRepository` implements neutral repository protocols against canonical files, while `JsonlAuditRepository` records every successful mutation. SQLite is not introduced in M1.

**Tech Stack:** Python 3.12, Pydantic v2, PyYAML, pytest, uv.

---

### Task 1: Establish the Python test harness

**Files:**
- Create: `pyproject.toml`
- Modify: `.gitignore`
- Create: `core/__init__.py`
- Create: `adapters/__init__.py`
- Create: `adapters/storage/__init__.py`
- Create: `tests/conftest.py`

- [x] **Step 1: Add the minimum project and test configuration**

Declare Python `>=3.12`, Pydantic v2, PyYAML, pytest, and pytest-cov. Configure pytest to use `tests/`, strict markers/config, and the repository root on `pythonpath`. Ignore `.venv/`, caches, build artifacts, `.env`, local databases, and logs without ignoring canonical `brain/` assets.

- [x] **Step 2: Create and verify the isolated environment**

Run: `uv sync --python 3.12`

Expected: a local `.venv` with Python 3.12 and locked dependencies.

Run: `uv run python --version; uv run pytest --collect-only`

Expected: Python 3.12.x and pytest exit code 5 with `no tests collected` before tests are added. Exit code 5 is the documented empty-suite baseline, not a test failure.

### Task 2: Implement typed identifiers and common invariants using TDD

**Files:**
- Create: `tests/unit/domain/test_ids.py`
- Create: `tests/unit/domain/test_common.py`
- Create: `core/domain/ids.py`
- Create: `core/domain/common.py`
- Create: `core/domain/__init__.py`

- [x] **Step 1: Write failing ID tests**

Test that `new_id("src")` starts with `src_`, produces unique lowercase values, and rejects unsupported prefixes. Test Pydantic `SourceId` validation rejects `knw_...`.

- [x] **Step 2: Verify RED**

Run: `uv run pytest tests/unit/domain/test_ids.py -q`

Expected: collection failure because `core.domain.ids` does not exist.

- [x] **Step 3: Implement minimal typed IDs**

Implement the required prefix registry, UUID4-based generator, and Pydantic `AfterValidator` aliases for all V1 IDs.

- [x] **Step 4: Verify GREEN**

Run: `uv run pytest tests/unit/domain/test_ids.py -q`

Expected: all ID tests pass.

- [x] **Step 5: Repeat RED/GREEN for the common envelope**

Test immutable models, forbidden extra fields, positive versions, UTC-aware timestamps, updated time not before creation, typed provenance, and typed relations. Implement `DomainObject`, `Provenance`, and `Relation` only after the tests fail for the intended reason.

### Task 3: Implement every required V1 schema using TDD

**Files:**
- Create: `tests/unit/domain/test_models.py`
- Create: `core/domain/source.py`
- Create: `core/domain/knowledge.py`
- Create: `core/domain/experience.py`
- Create: `core/domain/capability.py`
- Create: `core/domain/project.py`
- Create: `core/domain/runtime.py`
- Create: `core/domain/audit.py`

- [x] **Step 1: Write one focused failing test per object family**

Cover Source, Knowledge, Experience, Decision, Rule, SOP, Skill, Capability, Project, Task, ContextPack, AgentDefinition, ToolDefinition, AuditEvent, and Job. Assert typed prefixes, required provenance/status, required Knowledge sources, active Rule origin, verified Capability evidence/timestamp, and ContextPack selection records.

- [x] **Step 2: Verify RED**

Run: `uv run pytest tests/unit/domain/test_models.py -q`

Expected: collection failure because the object modules are absent.

- [x] **Step 3: Implement the minimal Pydantic models**

Use narrow enums and focused files. Keep models frozen, forbid unknown fields, serialize enums/timestamps predictably, and avoid imports from adapters, FastAPI, Typer, SQLAlchemy, or concrete providers.

- [x] **Step 4: Verify GREEN and all domain tests**

Run: `uv run pytest tests/unit/domain -q`

Expected: all domain tests pass with no warnings.

### Task 4: Define neutral repository ports using TDD

**Files:**
- Create: `tests/unit/ports/test_repository_contracts.py`
- Create: `core/ports/repositories.py`
- Create: `core/ports/__init__.py`

- [x] **Step 1: Write and verify failing protocol tests**

Assert the module exposes Repository plus named Source, Knowledge, Experience, Decision, Rule, SOP, Skill, Capability, Project, Task, ContextPack, Job, and Audit repository protocols with create/get/list/update/history/restore or query operations as appropriate.

- [x] **Step 2: Implement protocols and verify GREEN**

Use `typing.Protocol` and generics only. Run: `uv run pytest tests/unit/ports -q`.

### Task 5: Implement canonical YAML serialization and layout using TDD

**Files:**
- Create: `tests/unit/storage/test_serialization.py`
- Create: `tests/unit/storage/test_layout.py`
- Create: `adapters/storage/serialization.py`
- Create: `adapters/storage/layout.py`

- [x] **Step 1: Write failing tests**

Assert stable UTF-8 YAML round trips, semantic SHA-256 hashes, canonical paths from object type/ID, history paths by version, rejection of traversal IDs, and no adapter-specific path in domain objects.

- [x] **Step 2: Verify RED, implement minimally, verify GREEN**

Run focused tests before and after implementation. Use `yaml.safe_load/safe_dump`, Pydantic JSON-mode dumps, and `pathlib.Path`.

### Task 6: Implement append-only Audit and atomic canonical repositories using TDD

**Files:**
- Create: `tests/unit/storage/test_audit_repository.py`
- Create: `tests/integration/test_canonical_repository.py`
- Create: `adapters/storage/atomic.py`
- Create: `adapters/storage/audit.py`
- Create: `adapters/storage/repositories.py`
- Create: `brain/README.md`

- [x] **Step 1: Write Audit RED tests**

Test UTF-8 JSONL append/query, actor/action/object/reason/version/hash fields, correlation filtering, and malformed-line reporting without exposing secrets.

- [x] **Step 2: Implement Audit and verify GREEN**

Use one JSON object per line, flush and `fsync`, and never mutate prior events.

- [x] **Step 3: Write canonical repository RED tests**

Test create/get/list, duplicate rejection, sequential update, history, rollback-as-new-version, cross-model isolation, audit per mutation, semantic hashes, and rollback of the canonical file when audit append raises.

- [x] **Step 4: Implement minimal repository behavior**

Use same-volume temporary files plus `os.replace`; write immutable history; restore prior current/history state when audit fails; never use SQLite.

- [x] **Step 5: Verify focused and full GREEN**

Run: `uv run pytest tests/unit/storage tests/integration/test_canonical_repository.py -q`

Run: `uv run pytest -q`

Expected: all tests pass with no warnings.

### Task 7: Review, document, direction-check, and commit M1

**Files:**
- Create: `docs/architecture-reviews/M1.md`
- Modify: `docs/superpowers/plans/2026-08-26-m1-canonical-core.md`

- [x] **Step 1: Run architecture and quality gates**

Run domain import checks, `uv run pytest -q`, `uv run pytest --cov=core --cov=adapters.storage --cov-report=term-missing`, `git diff --check`, and inspect `git diff --stat` plus changed paths.

- [x] **Step 2: Run the mandatory 14-point direction check**

Record implemented evidence and honestly partial future modules. Correct any deviation before proceeding.

- [x] **Step 3: Commit M1**

Run: `git add <M1 files> && git commit -m "feat: add canonical domain storage"`

Expected: one scoped M1 commit on `v1-implementation`, clean worktree, then transition to M2.
