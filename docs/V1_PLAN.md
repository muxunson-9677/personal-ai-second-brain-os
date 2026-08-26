# V1 Delivery Plan

Every milestone follows `Inspect → Plan → Implement → Test → Review → Commit → Direction Check`. Production behavior is implemented test-first. Each milestone has a dedicated detailed plan under `docs/superpowers/plans/` before code changes.

| Milestone | Deliverable | Acceptance gate |
| --- | --- | --- |
| M0 | Git baseline and normative architecture documents | document contract check, architecture self-review, commit |
| M1 | domain schemas, typed IDs, canonical repository, version history, atomic writes, Audit | schema/repository unit tests; canonical mutation audit integration test |
| M2 | SQLite/FTS projections, rebuild, job/runtime projection, health consistency | rebuild/search/restart/inconsistency tests |
| M3 | Raw capture and TXT/Markdown/PDF/folder/URL/Git metadata ingestion | duplicate Raw/Source test; parser failure preserves retryable Source/Job |
| M4 | candidates, curator, existing Knowledge matching, conflict, history/rollback | similar-source non-duplication and rollback tests |
| M5 | Experience, Decision, feedback, root cause, Rule creation | error feedback creates audited Experience and Rule |
| M6 | SOP, Skill metadata/lifecycle, Capability Registry relationships/maturity | broken-link, evidence, and no-fake-metrics tests |
| M7 | Project create/update/status/resume | cold-restart resume restores all required fields |
| M8 | Task runtime, retrieval, Context Compiler, Manual Handoff | relevant Rule inclusion; full-brain exclusion; adapter-neutral export |
| M9 | complete CLI/API and restrained React console | endpoint/CLI integration; UI real-data and honest-empty-state tests |
| M10 | logs, health, recovery, integration hardening and all golden flows | full backend/frontend build/test plus 14-item DoD evidence |

## Commit and review policy

Each milestone ends with one scoped commit after its full verification gate. If a milestone legitimately needs three commits, run the direction check immediately after the third. Do not combine unrelated milestones in a commit. The user owns history; no reset, rewrite, force push, or destructive cleanup is allowed without authorization.

Direction reviews are stored at `docs/architecture-reviews/M0.md` through `M10.md` and use the required 14-point format. A failed constitutional check blocks the next module until corrected and retested.

## Technology baseline

- Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite/FTS5, Typer, PyYAML, pytest.
- React, TypeScript, Vite, Vitest, Testing Library.
- File-safe writes use standard-library temporary files and replace operations.
- Optional PDF parsing uses a mature local library selected during M3 and recorded in its plan.
- No cloud service is needed for core or acceptance tests.

## Scope controls

M0–M8 prioritize the compounding core before UI. M9 may expose only real implemented services. Features outside V1 remain explicit `Not configured`, `Not available`, or `Pending`. Vector, graph, MCP, multi-agent, cloud sync, and autonomous execution stay behind interfaces and are not speculative implementations.
