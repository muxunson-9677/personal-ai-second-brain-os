# V1 Acceptance Tests

Status claims require fresh command output. Fixtures are desensitized and are never shown as real user metrics.

## Automated golden flows

### A — Ingestion, provenance, deduplication, and search

Given a local article fixture, ingest it twice. Assert one immutable Raw fingerprint, one Source identity, at least one canonical source-linked Knowledge object after curation, and a searchable FTS result. Ingest a highly related second fixture and assert existing-knowledge matching chooses an audited merge/update/conflict decision instead of mechanically duplicating Knowledge.

### B — Error immunity

Create a project Task and submit “这个错误以后不要再犯：修改单页的时候不要碰 Sidebar。” Assert an error Experience, an origin-linked active prevention Rule, project links, and AuditEvents. Restart application composition, create a similar UI page task, compile context, and assert the Rule ID/text is included with a task-type/keyword selection reason. Create an unrelated task and assert the Rule is not blindly included.

### C — Positive reflection

Complete a task with real test evidence and submit “这个结果很好，沉淀下来。” Assert a Success Experience and an audited staged Pattern/SOP/Skill candidate, or a persisted explicit reason why no promotion is warranted. Capability evidence updates only when the referenced evaluated Task exists.

### D — Project resume and recovery

Create a Project with goal, current state, recent work, active Decision, constraints, LOCK, pending Task, recent Experience, and recommended next action. Destroy and recreate application services without deleting files. Assert `continue project` restores every field.

### E — Knowledge history and rollback

Create and update Knowledge. Assert immutable versions and audit hashes. Roll back to version 1 and assert the current object becomes a new version with version-1 content and rollback provenance.

### F — Agent, provider, UI, and Obsidian independence

Generate an Execution Package through `ManualHandoffAdapter`, switch to a deterministic test adapter, and assert canonical object hashes do not change. Run CLI golden flows with the API, frontend, Obsidian, and real model providers absent.

## API contract

Integration tests cover every endpoint listed in `MASTER_SPEC.md`, success/error status, schema, persistence, and no secret leakage. Unknown resources return explicit errors. Unconfigured provider actions return an honest availability state.

## CLI contract

Typer tests cover `brain ingest`, `search`, `ask`, `task`, `continue`, `feedback`, `capabilities`, `health`, and `project`. Commands work from a clean local data directory and emit stable machine-readable JSON when requested.

## Console contract

Component tests verify the primary prompt, all required navigation, real API loading/empty/error states, and absence of fabricated statistics. A production build must succeed. A real browser smoke test verifies core source-to-screen flows in M10; component tests alone do not prove visual acceptance.

## Health and operations

Tests inject and report broken relations, missing Raw, source-less Knowledge, staging backlog, duplicate IDs, and index inconsistency without silently deleting data. Logs cover runtime, errors, audit, and jobs while redacting configured secret values.

## Definition of Done evidence table

| DoD item | Primary proof |
| --- | --- |
| Console runs | frontend production build plus browser smoke |
| File enters Raw | Golden A filesystem assertion |
| Raw generates Knowledge | Golden A pipeline assertion |
| Knowledge has Source | schema plus Golden A provenance assertion |
| Experience saves | Golden B/C canonical and restart assertions |
| Error forms Rule | Golden B |
| Rule enters similar Context | Golden B after cold restart |
| Project resumes | Golden D |
| Capability Registry queries real relationships | M6 integration and API/CLI tests |
| ContextPack generates with selection | M8 unit/integration tests |
| Execution Package is agent-neutral | Golden F |
| Audit is queryable | mutation tests plus API/CLI tests |
| Restart loses no durable state | Golden B/D and index rebuild tests |
| All tests pass | fresh backend full suite, frontend full suite/build, golden-flow command |

V1 is blocked if any row lacks current evidence.
