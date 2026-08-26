# Data Model

## Common envelope

Every durable object has:

```yaml
id: <typed stable id>
version: 1
created_at: <UTC ISO-8601>
updated_at: <UTC ISO-8601>
status: <type-specific status>
provenance:
  actor: <user | system | adapter id>
  source_ids: []
  reason: <why this object exists or changed>
```

IDs use lowercase prefixes: `src_`, `knw_`, `exp_`, `dec_`, `rule_`, `sop_`, `skill_`, `cap_`, `prj_`, `task_`, `ctx_`, `agent_`, `tool_`, `audit_`, and `job_`. IDs are immutable. References store IDs, never filesystem paths as identity.

All timestamps are UTC internally. Enumerations are serialized as stable lowercase strings. Unknown fields are rejected in domain validation so schema drift is explicit.

## Objects

### Source

Adds `type`, `title`, `source_uri`, `local_path`, `ingested_at`, `author`, `published_at`, `language`, `content_hash`, `mime_type`, optional `project_id`, processing status, acquisition metadata, license note, and relations. Raw bytes are immutable; reprocessing updates the manifest version, not the Raw file.

### Knowledge

Adds `type`, `title`, `summary`, `body`, domains/keywords, `sources`, confidence, verification status, validity window, conflict state, importance, and typed relations. Knowledge must have at least one Source unless explicitly marked as user-authored knowledge with provenance. Updates create history; rollback writes a new version based on an old version.

### Experience

Adds type (`success`, `failure`, `error`, `incident`, `experiment`, `feedback`, `lesson`, `postmortem`, `observation`, `preference`, `constraint`), title, optional project/task, context, expected, actual, impact, root causes, resolution, verification evidence, lessons, prevention-rule IDs, and source IDs. Experience describes an observed event, not a universal claim.

### Decision

Adds project, question, decision, reasons, alternatives, rejected reasons, status (`active`, `superseded`, `reversed`), and `superseded_by`. Only active decisions are automatically selected for Project context.

### Rule

Adds name, trigger terms/task types, conditions, rule text, severity (`advisory`, `required`, `veto`), origin Experience, verification method, importance, and active status. A Rule without an origin and audit record cannot become canonical.

### SOP

Adds name, purpose, inputs, ordered steps, veto rules, outputs, success criteria, evidence, lifecycle status, and version. It describes what to do; it is not itself an executable Skill package.

### Skill

Adds name, description, package path, linked SOPs, inputs/outputs, required tools, tests/evals, compatible agent capabilities, lifecycle status, and evidence. The package layout is `SKILL.md`, `skill.yaml`, `examples/`, `scripts/`, `tests/`, `resources/`, and `evals/`.

### Capability

Adds name, description, inputs, outputs, linked Knowledge/Experience/SOP/Skill IDs, required Tool IDs, known failures, evaluator/regression IDs, evidence, maturity `L0`–`L5`, verification state, metrics derived from audits, and `last_verified`. Metrics are never hand-invented.

### Project

Adds name, goal, current state, architecture, constraints, locked decisions/files, milestones, active/completed/pending tasks, linked Decisions/Experiences/Capabilities, important files/repositories, recent work, last session summary, and recommended next action.

### Task

Adds original request, project, task type, goal, constraints, risk, required capabilities, ContextPack, plan, executor assignments, status, results, evaluation, and completion time. Executor assignments reference neutral AgentDefinition IDs.

### ContextPack

Adds Task and Project summaries, relevant Knowledge/Experience/errors/Decisions/Capabilities/Skills/Rules/regressions, acceptance criteria, permissions, prohibited actions, selection reasons/scores, compilation policy version, and token/size budget.

### AgentDefinition and ToolDefinition

AgentDefinition describes an adapter contract and supported input/output capabilities without embedding agent-specific behavior in core. ToolDefinition describes a callable tool, permissions, side effects, inputs/outputs, and availability.

### AuditEvent

Adds actor, action, object type/id, timestamp, reason, source IDs, before/after versions, before/after content hashes, outcome, and correlation ID. Canonical mutations require a successful append to the audit JSONL log.

### Job

Adds kind, Source, stage, state, attempts, retry eligibility, last error category/message after redaction, timestamps, and output IDs. Job runtime can be projected in SQLite; a durable JSON representation permits recovery.

## Canonical locations

```text
brain/01_raw/<category>/<sha256>/<original-name>
brain/01_raw/manifests/<source-id>.yaml
brain/02_knowledge/<knowledge-id>.yaml
brain/03_experience/<type>/<experience-id>.yaml
brain/04_decisions/<decision-id>.yaml
brain/05_capabilities/registry/<capability-id>.yaml
brain/05_capabilities/sops/<sop-id>.yaml
brain/05_capabilities/skills/<skill-name>/...
brain/05_capabilities/rules/<rule-id>.yaml
brain/06_projects/<project-id>/project.yaml
brain/06_projects/<project-id>/tasks/<task-id>.yaml
brain/07_staging/<candidate-id>.yaml
brain/08_context/<context-id>.yaml
brain/09_outputs/<task-id>/execution-package.md
brain/99_system/audit/YYYY-MM-DD.jsonl
brain/99_system/jobs/<job-id>.yaml
brain/99_system/history/<object-id>/<version>.yaml
```

Relations are validated against known typed IDs. Broken relation detection reports rather than silently removing references.
