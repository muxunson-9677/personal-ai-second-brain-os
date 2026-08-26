# V1 Definition of Done Evidence

Date: 2026-08-26
Scope: `second_brain_master_spec.md` and `second_brain_codex_prompt.md`
Milestone provenance: M0 `0114c339`, M1 `70d2b0e`, M2 `8da848f`, M3 `f3e7ea1`, M4 `ef15e35`, M5 `4167527`, M6 `d477d88`, M7 `1a5fe03`, M8 `1d41891`, M9 `a1f36b1`, M10 `28ad0a58331db142aa7884a72dfd279b4da80b3f`.

## Acceptance verdict

**V1 Definition of Done: PASS.** All 14 conditions are satisfied on the committed M10 tree. The final independent review reports `Critical: NONE`, `Important: NONE`, and `Ready to merge: Yes`. The decisive requirement is proven by Golden B: an Error Experience creates a Rule, a cold restart occurs, a semantically similar later Task automatically receives that Rule in its ContextPack, and an unrelated Task does not.

## Requirement-by-requirement evidence

| # | Required result | Status | Current evidence |
| --- | --- | --- | --- |
| 1 | Console can run | PASS | Production build passes; `npm run test:e2e` starts isolated uvicorn/Vite processes and operates the real Console in Chromium at desktop and mobile sizes. |
| 2 | File enters Raw | PASS | Golden A ingests a real Markdown fixture and asserts its content-addressed Raw artifact and Source exist. |
| 3 | Raw generates Knowledge | PASS | Golden A explicitly curates the staged candidate into canonical Knowledge; duplicate ingestion does not duplicate Raw, Source, or Knowledge. |
| 4 | Knowledge has Source | PASS | Golden A asserts provenance and source IDs; Brain Health separately reports `knowledge_without_source` corruption. |
| 5 | Experience can be saved | PASS | Golden B saves Error Experience; Golden C saves verified Success Experience. Both survive repository reads. |
| 6 | Error forms Rule | PASS | Golden B records Error feedback and asserts the origin-linked canonical Rule and Audit trail. |
| 7 | Rule enters the next similar Task Context | PASS | Golden B cold-restarts, creates similar and unrelated Tasks, then asserts automatic inclusion only in the similar ContextPack. This is the critical V1 acceptance test. |
| 8 | Project can be restored | PASS | Golden D restores Goal, state, decisions, locks, pending items, Task links, and recommended action after cold restart. |
| 9 | Capability Registry can be queried | PASS | `tests/integration/test_capability_registry.py` proves relationship resolution, honest zero metrics, broken-link reporting, and evidence-gated verification; CLI/API expose it. |
| 10 | Context Pack can be generated | PASS | `tests/integration/test_context_runtime.py` proves bounded, explainable relevant-context selection and persisted ContextPack generation. |
| 11 | Execution Package can be handed to any Agent | PASS | Golden F and the runtime integration test produce an Agent-neutral package; replacing Manual Handoff does not change Core or canonical hashes. |
| 12 | Audit can be viewed | PASS | Golden E queries versioned Audit, inspects history, rolls Knowledge back, and asserts rollback Audit. CLI/API expose the append-only log; Health detects version/hash divergence. |
| 13 | Restart does not lose data | PASS | Golden B and D rebuild composition after cold restart; the projection rebuild test deletes SQLite and reconstructs it from canonical files. |
| 14 | All tests pass | PASS | Final backend: 103/103 with 93% Core/Adapter coverage. Frontend: 5/5. Production TypeScript/Vite build, self-contained browser smoke, direction checker, locked dependency check, compile, CLI smoke, and diff check pass. |

## Golden flows

- **A — ingestion and curation:** Raw + Source + Knowledge, provenance, exact deduplication, related-source merge/update decision, and search.
- **B — error immunity:** Error → Experience → Rule → cold restart → similar Task Context; unrelated Task exclusion.
- **C — positive reflection:** verified success stages a reviewable SOP candidate and links real Experience/Task evidence to explicitly required Capabilities without upgrading status or metrics. The candidate can be promoted to a Canonical SOP or rejected through Inbox curation; unverified success persists resolved `no_promotion` and adds no evidence.
- **D — project memory:** complete Project Resume after restart.
- **E — version safety:** Knowledge history, rollback, and Audit.
- **F — adapter independence:** optional UI/provider/Obsidian are not required; Manual Handoff replacement leaves canonical memory unchanged.

## Operational evidence

- Brain Health reconciles current Canonical, every successful Audit/history version, Source/Raw SHA-256, relations, reflection records, staging, and SQLite. It requires unique contiguous versions, validates each `before_hash`/`after_hash` link in version order, and inventories History in both directions. Paired Audit/History deletion, reordered Audit lines, severed hash chains, deleted current files, Raw tampering, malformed files, and index drift are adversarially tested. Raw hashes are streamed in bounded chunks.
- A corrupt SQLite file is preserved as a `.corrupt-*` artifact, rebuilt from canonical files, and reported as `projection_recovered` without preventing startup.
- One cross-process lock spans Canonical/History/Audit/SQLite publication and Health snapshots, plus Raw and staging critical sections. Tests cover six identical creates and coordinated v1/v2 projection ordering.
- Runtime, error, and job logs are separate secret-redacted JSONL records; Audit remains separate. Compound keys, structured Cookie/session/private-key/header fields, URL tokens, DSN passwords, PEM keys, and reserved metadata are tested. Logger initialization and later log I/O failures degrade observability without changing canonical business outcomes.
- Success reflection is a durable pending/resolved lifecycle. Per-Capability evidence progress and a stable SOP target ID are persisted before dependent work. Injected failures during reflection creation, Capability updates, and SOP linking resume idempotently after restart without duplicate SOPs. Malformed Reflection YAML does not block startup and is Health-visible; Project/Task ownership is enforced before feedback persistence.
- The constraint checker runs inside normal pytest and requires M0–M10 direction reviews, dependency direction, Agent neutrality, required CLI/API contracts, and absence of specified fake UI markers.

## Final verification commands and results

Run from the M10 worktree unless noted:

```powershell
uv run pytest -q --cov=core --cov=adapters --cov-report=term-missing
# 103 passed; TOTAL 2534 statements, 93% coverage

Set-Location frontend
npm test
# 1 test file, 5 tests passed
npm run build
# TypeScript checks passed; Vite production build passed
npm run test:e2e
# isolated uvicorn + Vite + Chromium passed; exactly one allowlisted 404
```

The closeout gate additionally runs:

```powershell
uv lock --check
uv run python scripts/check_constraints.py
uv run python -m compileall -q core adapters parsers application interfaces scripts
uv run brain --help
git diff --check
```

## Real browser evidence

Result JSON: `E:\AgentData\Codex\visualizations\2026\08\26\01a03e1c-10f5-75d0-afd2-bbe3790822b0\browser-evidence-v1-final\browser-smoke.json`

Screenshots:

- `desktop-home.png` — real primary prompt and actions at 1440×900.
- `desktop-health.png` — real degraded Health state caused only by the intentionally pending staging candidate.
- `mobile-home.png` — real initial Home at 390×844; prompt visible and no horizontal overflow.

The self-contained run recorded zero unexpected browser console errors and zero unexpected failed responses. Its allowlist contains exactly one response: the deliberate missing-Project 404 used to verify the honest error state.
The result JSON also records the tested Git commit and a SHA-256 digest of `git status --short`; the final post-closeout run is required to carry the current closeout commit and the empty-status digest.

## Explicit V1 boundaries

- Model synthesis and URL fetching require configured adapters and are reported as `not_configured`; no output is fabricated.
- V1 exports a Manual Handoff package and does not claim autonomous Agent execution.
- The Console is functional and evidence-backed, not a final visual-design system. These are post-V1 opportunities, not missing V1 loops.
