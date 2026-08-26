# Runtime

## Task pipeline

```text
User request
→ Project Resolver
→ Task Classifier
→ Relevant Memory Retrieval
→ Context Compiler
→ Execution Package
→ Agent Adapter
→ Result and Evaluation
→ Reflection candidates
```

Each stage consumes and produces typed objects. Stage outcomes share a correlation ID for logs and audit.

## Resolution and classification

Project Resolver uses an explicit project ID/name first, then active-project metadata. Ambiguous destructive or high-risk routing asks the user; ordinary unmatched requests create an unassigned Task.

The deterministic V1 Task Classifier recognizes ingestion, search/ask, project resume, task creation, positive feedback, error feedback, capability query, and health intents. Provider-assisted classification is optional and must return the same neutral classification schema.

## Retrieval and selection

Candidate retrieval is bounded by object type. Each candidate records a score breakdown:

```text
project match      0..30
task-type match    0..20
FTS/keyword match  0..20
metadata match     0..10
importance         0..10
recency            0..10
```

Active `veto` and `required` Rules that pass trigger conditions are selected before optional items. Active project Decisions and LOCK constraints are mandatory. Optional Knowledge, Experience, Capabilities, Skills, and regressions fill per-type budgets. Deduplication operates on object ID/version and normalized content hash.

The compiler never reads the entire brain into one prompt. It records excluded counts, selected IDs/versions, score/reason, policy version, and size budget in the ContextPack.

## Execution Package

The agent-neutral package contains:

- task goal and original request;
- project current state and recommended next action;
- file/scope allowlists and LOCKs;
- constraints, permissions, and prohibited actions;
- acceptance criteria;
- selected Rules, Experiences, Decisions, Knowledge, Capabilities, Skills, and regressions;
- an execution plan slot and result/evaluation contract.

`ManualHandoffAdapter` exports stable Markdown and returns its path/content. It does not execute an agent or claim success. Future adapters consume the same package contract.

## Result and reflection

Task results are recorded with executor identity, output references, timestamps, and evaluation. Feedback produces Experience and staged reflection candidates. Canonical promotion passes through Memory Curator and Audit. A provider failure produces an explicit partial/failed state; it cannot erase existing task state.

## Independent operation

The CLI composes runtime services directly and works without the API or frontend. FastAPI exposes the same application services. React is optional. Obsidian and any specific agent/provider are optional.
