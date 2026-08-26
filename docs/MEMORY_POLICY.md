# Memory Policy

## Separation of memory types

- Raw and Source answer what was encountered.
- Knowledge answers what is believed generally and why.
- Experience answers what actually happened in this user's work.
- Decision records an explicit choice and its alternatives.
- Rule turns verified experience into future guidance or a veto.
- Capability records demonstrable ability, not mere familiarity.

One object type cannot substitute for another. Summaries never overwrite Raw.

## Admission policy

User-authored structured objects may enter canonical storage after schema validation and an AuditEvent. Agent/AI-derived durable content always enters Staging first.

The Memory Curator returns exactly one decision:

| Decision | Effect |
| --- | --- |
| `REJECT` | Keep the audit outcome; do not promote candidate content |
| `MERGE` | Combine candidate evidence into an existing object as a new version |
| `UPDATE` | Replace selected fields of an existing object as a new version |
| `KEEP` | Retain in Staging without canonical promotion |
| `PROMOTE` | Create a new canonical object |
| `ASK_USER` | Retain in Staging and mark the blocking question |

Every decision records candidate ID, matching candidates, rationale, actor/provider, confidence when applicable, and resulting object/version.

## Existing Knowledge Matching

Before new Knowledge promotion, candidates are matched by normalized title, keywords, FTS overlap, domains, source metadata, and explicit relations. High similarity does not silently merge; deterministic policy chooses `MERGE`, `UPDATE`, or `ASK_USER`. Conflicting claims set a conflict flag and preserve both provenance chains.

## Error immunity policy

The feedback intent “这个错误以后不要再犯” starts a structured flow:

1. record task/project context, expected and actual behavior;
2. create an `error` or `failure` Experience;
3. record root cause and resolution, or explicitly mark them unverified;
4. derive a staged prevention Rule with trigger terms/task types and severity;
5. curate and audit the Rule;
6. add a regression specification;
7. during later Context compilation, score active Rules by project, task type, keywords, metadata, recency, and importance;
8. include matching veto/required Rules and record the selection reason;
9. evaluate whether the rule prevented recurrence and update evidence.

Unverified root causes remain marked unverified; the system must not fabricate certainty.

## Success and reflection policy

“这个结果很好，沉淀下来” creates a Success Experience tied to real task evidence. Reflection may create staged Pattern, SOP, Skill, or Capability evidence candidates. It must either create an audited candidate or record a concrete reason that promotion is not warranted.

## Versioning, rollback, and deletion

Canonical updates are append-version operations. Rollback creates a new current version whose provenance names the restored version; history is not rewritten. Destructive deletion of user data requires explicit user authorization. Normal retirement changes status to archived/deprecated and preserves history and audit.

## Privacy and external context

Local canonical files remain local unless a user-authorized provider or adapter is invoked. The Context Compiler sends only selected items. Secret-like values are redacted from logs and excluded from exported context unless explicitly required and authorized.
