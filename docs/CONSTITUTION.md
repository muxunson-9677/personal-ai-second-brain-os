# Personal AI Second Brain OS Constitution

Status: normative
Version: 1.0
Effective date: 2026-08-26

## Purpose

Personal AI Second Brain OS is a local-first, agent-neutral, capability-oriented, continuously learning cognitive and execution system. Its durable value is the closed loop from source acquisition to reusable knowledge, lived experience, rules, procedures, skills, capabilities, task execution, evaluation, and reflection.

This constitution overrides implementation convenience. A change that conflicts with it must not be merged until the architecture is corrected or the user explicitly changes the product definition.

## Non-negotiable principles

1. **Agent-neutral core.** Core schemas, repositories, retrieval, curation, runtime, and audit cannot depend on Codex, Cursor, Hermes, DSH, Tree, Workbody, or any other concrete executor. Executors connect through an adapter interface.
2. **Files are canonical.** Durable assets use Markdown, YAML, JSON, JSONL, raw files, and Git. SQLite is a rebuildable projection for indexing, FTS, runtime state, relations, jobs, metrics, and audit queries; it is never the only source of durable knowledge.
3. **Obsidian is only a viewer.** The system must ingest, search, compile context, resume projects, and export execution packages with Obsidian closed or absent.
4. **Core concepts remain distinct.** Source, Knowledge, Experience, Decision, Rule, SOP, Skill, Capability, Project, Task, ContextPack, and AuditEvent are separate traceable objects. The product must not collapse into a generic RAG chatbot.
5. **Generated memory is staged.** AI- or agent-generated durable content enters `brain/07_staging/` and is promoted only through a Memory Curator decision: `REJECT`, `MERGE`, `UPDATE`, `KEEP`, `PROMOTE`, or `ASK_USER`.
6. **Errors create immunity.** A failure must be able to produce an Experience, root cause, resolution evidence, a prevention Rule, and a regression. A relevant later task must automatically receive that rule in its ContextPack.
7. **Capabilities require evidence.** Knowledge alone cannot make a Capability verified. Maturity and status depend on linked SOPs, Skills, tools, evaluators, regressions, execution evidence, and verification timestamps.
8. **Context is selected, not dumped.** The Context Compiler uses project, task type, FTS, metadata, recency, importance, and veto rules. It must not send the whole brain to an executor.
9. **No fabricated state.** UI, CLI, APIs, fixtures, and reports must never present invented counts, executions, success rates, billing, or verification. Missing functions are labeled `Not configured`, `Not available`, or `Pending`.
10. **Recoverability and traceability.** Canonical changes are versioned and audited with actor, time, reason, provenance, and before/after versions. Rebuilding indexes or restarting the app must not lose durable Projects, Tasks, Knowledge, Audit, or Jobs.
11. **Progressive implementation, complete architecture.** V1 stays a modular monolith and avoids Kafka, Kubernetes, distributed queues, large graph databases, and premature semantic indexing, while retaining provider, storage, agent, and retrieval interfaces for later expansion.
12. **Local privacy by default.** Secrets remain in ignored environment files, logs redact sensitive values, and external providers receive only explicitly compiled context.

## Dependency rule

Dependencies point inward:

```text
UI / CLI / API / Agent adapters
              ↓
        Application services
              ↓
 Domain models and repository/provider ports
              ↑
 File repositories / SQLite projections / provider adapters
```

Domain code cannot import FastAPI, Typer, React, SQLite drivers, concrete model SDKs, or concrete agent adapters.

## Mandatory architecture review

Run and record `docs/architecture-reviews/Mx.md`:

- after every milestone;
- after every third commit since the last review;
- before moving between core modules;
- after a substantial implementation block;
- immediately when a possible conflict with this constitution or `docs/MASTER_SPEC.md` appears.

The review reports all 14 checks from the construction specification as `符合`, `部分符合`, or `不符合`, followed by risks, corrections, remaining V1 gaps, and the next milestone. Minor deviations are corrected before continuing. Major deviations stop feature work until the correction and related tests pass.

Only product-definition ambiguity, deletion of user data, a major irreversible architecture change, or high-risk permissions may pause execution for a user decision.

## Definition of Done veto

V1 cannot be declared complete unless every item in `docs/ACCEPTANCE_TESTS.md` passes with fresh evidence. The decisive veto test is:

```text
record a real error → create Experience and Rule
→ restart the system → create a similar Task
→ ContextPack automatically contains the relevant Rule
```
