# Capability Model

## Distinctions

- **SOP:** human-readable process knowledge with inputs, steps, veto rules, outputs, and success criteria.
- **Skill:** an executable and testable agent package that may implement one or more SOPs.
- **Capability:** the evidence-backed ability to produce defined outputs from defined inputs under known constraints.

Knowledge can inform a capability but cannot verify it.

## Registry relationship

```text
Capability
├─ Knowledge: why and what is known
├─ Experience: what actually happened
├─ SOPs: prescribed process
├─ Skills: executable packages
├─ Tools: required interfaces and permissions
├─ Known failures: observed risks
├─ Evaluators: how quality is judged
├─ Regressions: failures that must not recur
└─ Evidence: real task/audit/version references
```

Every referenced ID is validated. Registry queries return relationship resolution status so a broken link cannot look healthy.

## Maturity

| Level | Meaning | Minimum evidence |
| --- | --- | --- |
| L0 | Identified | name, purpose, inputs, outputs |
| L1 | Documented | linked source-backed Knowledge and draft SOP |
| L2 | Repeatable | approved SOP and at least one real execution Experience |
| L3 | Tested | evaluator plus passing regression/acceptance evidence |
| L4 | Verified | repeated successful executions, known failures, current verification |
| L5 | Autonomous | adapter-executable workflow, guarded permissions, monitoring, rollback, sustained evidence |

Maturity changes are explicit audited transitions. The registry never derives success counts from fixture data or increments success without a completed evaluated Task.

## Lifecycle

Capability status is `candidate`, `active`, `verified`, `degraded`, `deprecated`, or `blocked`. A failed regression may degrade a Capability. Verification has a timestamp and evidence IDs. Stale verification is shown as stale rather than silently treated as current.

Skill status is `draft`, `tested`, `active`, `deprecated`, or `blocked`. Skill packages must include metadata and may be invoked only when the chosen AgentDefinition and ToolDefinitions satisfy declared requirements.

## V1 query contract

Registry list/detail queries expose identity, maturity, status, inputs/outputs, all linked object IDs, resolved/broken links, evidence count, real execution metrics, last verification, and unavailable requirements. An empty registry is valid and must display an honest empty state.
