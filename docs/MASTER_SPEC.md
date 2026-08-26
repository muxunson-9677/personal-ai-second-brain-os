# Personal AI Second Brain OS — V1 Engineering Master Specification

Status: normative engineering condensation
Version: 1.0
Source specifications: `../second_brain_master_spec.md` and `../second_brain_codex_prompt.md`

## Product outcome

The system preserves what the user encountered, converts useful material into structured knowledge, records what actually happened as experience, promotes repeatable practices into capabilities, compiles relevant context for a new task, and learns from evaluated results.

The first compounding loop is complete only when an error recorded during one task produces a prevention rule that is automatically selected for a later similar task.

## Six layers

| Layer | Responsibility | V1 proof |
| --- | --- | --- |
| L1 Source / Raw | Preserve acquired material and provenance without overwriting originals | Raw file and Source manifest survive restart and deduplicate by fingerprint |
| L2 Knowledge / Wiki | Maintain structured, source-linked, versioned knowledge rather than one summary per source | Existing-knowledge matching, provenance, conflict flag, history and rollback |
| L3 Experience / Memory | Record actual successes, failures, incidents, experiments, feedback, decisions, lessons, preferences, and constraints | Experience and Decision repositories plus error-to-rule flow |
| L4 Capability | Describe what the system can demonstrably do | Registry links Knowledge, Experience, SOP, Skill, tools, evaluators, regressions, and evidence |
| L5 Runtime | Resolve tasks, retrieve relevant memory, compile context, and package execution | Manual handoff works through an agent-neutral adapter |
| L6 Reflection & Evolution | Evaluate results and update durable assets | Feedback creates audited staged candidates and verified promotions |

## V1 scope

V1 implements:

- canonical file storage, version history, IDs, relations, and audit;
- rebuildable SQLite/FTS5 projections and runtime/job state;
- TXT, Markdown, PDF, folder, URL-interface, and Git repository metadata ingestion;
- candidate knowledge extraction, existing-knowledge matching, source provenance, status, confidence, relation, conflict, history, and rollback;
- Experience, Decision, feedback, root cause, prevention Rule, and error immunity;
- SOP schema, Skill package metadata/lifecycle, and evidence-based Capability Registry;
- Project create/update/status/resume and restart recovery;
- Task classification, relevant retrieval, Context Compiler, Manual Handoff, and Markdown Execution Package export;
- an independent CLI, FastAPI API, and restrained React console backed by real state;
- runtime, error, audit, and job logs with secret redaction;
- Brain Health checks for broken relations, missing raw files, source-less knowledge, staging backlog, duplicate IDs, and index inconsistency;
- unit, integration, and golden-flow tests.

V1 does not require autonomous control of every agent, full embeddings, a graph database, internet-wide crawling, distributed jobs, cloud sync, mobile clients, or multi-user collaboration.

## Required user expressions

The CLI/API/UI must support equivalent flows for:

- 把这个收进去。
- 学会这里面的东西。
- 做一个 XXX。
- 继续 XXX 项目。
- 这个结果很好，沉淀下来。
- 这个错误以后不要再犯。
- 关于 XXX，我以前知道些什么？

Natural-language routing may be deterministic in V1. It must produce explicit structured actions and must not pretend that an unavailable model executed.

## Required interfaces

Repositories: Source, Knowledge, Experience, Decision, Rule, SOP, Skill, Capability, Project, Task, Audit, Job, and ContextPack. Business services use repository protocols rather than direct file or SQL access.

Providers: `LLMProvider`, `EmbeddingProvider`, `TranscriptionProvider`, and `OCRProvider`. V1 includes Manual and deterministic test providers plus one optional real-provider adapter. No provider is required for core operation.

Agent adapters: an executor-neutral interface with `ManualHandoffAdapter` as the V1 implementation. Switching adapters cannot alter canonical memory.

Parsers: text/Markdown, PDF, folder, URL input, and Git metadata. Parser/provider failure preserves captured Raw and a retryable Job state (`pending`, `running`, `partial`, `failed`, `completed`).

## Required commands and endpoints

CLI commands: `brain ingest`, `search`, `ask`, `task`, `continue`, `feedback`, `capabilities`, `health`, and `project`.

API endpoints:

- `POST /api/ingest`
- `GET /api/search`
- `POST /api/ask`
- `POST /api/tasks`
- `GET /api/tasks/{id}`
- `POST /api/feedback`
- `GET /api/projects`
- `GET /api/projects/{id}`
- `POST /api/projects`
- `GET /api/capabilities`
- `GET /api/health`
- `GET /api/audit`

## Required console

The first screen centers on “今天想做什么？” and exposes Home, Inbox, Projects, Knowledge, Experience, Capabilities, Activity, Brain Health, and Settings. It uses real API state; unavailable capabilities are labeled honestly.

## V1 Definition of Done

All fourteen conditions are veto requirements:

1. Console runs.
2. A file enters Raw.
3. Raw generates Knowledge.
4. Knowledge links to its Source.
5. Experience persists.
6. Error creates a Rule.
7. A relevant later task receives the Rule in Context.
8. Project resumes after restart.
9. Capability Registry is queryable and contains real relationships.
10. ContextPack is generated through relevant selection.
11. Execution Package can be handed to any agent.
12. Audit is queryable.
13. Durable state survives restart and the index can be rebuilt.
14. All required tests pass.

Detailed executable criteria are in `ACCEPTANCE_TESTS.md`.
