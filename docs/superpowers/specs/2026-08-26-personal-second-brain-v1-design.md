# Personal AI Second Brain OS V1 Design

## Approval basis

The user supplied and explicitly approved execution of `second_brain_master_spec.md` and `second_brain_codex_prompt.md`. Those documents define product intent and V1 scope. This design record maps that approved intent into the normative documents below without changing it:

- `docs/CONSTITUTION.md`
- `docs/MASTER_SPEC.md`
- `docs/ARCHITECTURE.md`
- `docs/DATA_MODEL.md`
- `docs/MEMORY_POLICY.md`
- `docs/CAPABILITY_MODEL.md`
- `docs/RUNTIME.md`
- `docs/V1_PLAN.md`
- `docs/ACCEPTANCE_TESTS.md`

## Selected approach

Use a local modular monolith with canonical open files, a rebuildable SQLite/FTS projection, inward-pointing domain/application boundaries, provider and agent ports, and three optional interfaces (CLI, API, React console). This is preferred over a script collection because the core concepts need stable independent lifecycles, and over microservices because V1 needs local recoverability and clear boundaries without distributed complexity.

## Rejected approaches

1. **SQLite-first RAG application:** initially faster search/UI work, but violates Files Are Canonical, under-models Experience/Capability/Project, and weakens audit/version recovery.
2. **Agent-specific memory plugin:** easier integration with one executor, but violates agent neutrality and makes switching executors lossy.
3. **Distributed event platform:** offers scale that V1 does not need while adding operational failure modes and slowing the core error-immunity proof.

## Core design decision

Canonical state changes atomically on disk and emits append-only audit. SQLite follows as a repairable projection. Generated durable content starts in Staging. The Context Compiler retrieves bounded candidates and records inclusion reasons. Manual handoff proves executor neutrality before any autonomous adapter. The error-to-rule-to-next-context golden test is the system-wide acceptance spine.

## Self-review

- Placeholders: none.
- Internal contradictions: none identified; SQLite is explicitly projection/runtime, not canonical knowledge.
- Scope: M0–M10 decomposes independent modules while preserving one end-to-end V1 acceptance spine.
- Ambiguities resolved: natural-language behavior may be deterministic in V1; a real provider is optional for core operation; user-authored structured objects may enter canonical after validation/audit while AI-derived content is staged.
