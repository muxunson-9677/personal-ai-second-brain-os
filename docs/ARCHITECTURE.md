# Architecture

## Shape

V1 is a local modular monolith with three separable surfaces:

```text
React console ─┐
Typer CLI ─────┼─> Application services ─> Domain ports
FastAPI ───────┘          │                    │
                          │                    ├─> Canonical file repositories
                          │                    ├─> SQLite/FTS projection
                          │                    ├─> Parser/provider adapters
                          │                    └─> Agent adapters
                          └─> Audit + job/log services
```

The Python application is the only required runtime. The frontend is a client of the API and does not own business state.

## Planned package boundaries

| Path | Responsibility | May depend on |
| --- | --- | --- |
| `core/domain/` | Pydantic domain objects, enums, identifiers, relations | Python/Pydantic only |
| `core/ports/` | Repository, provider, parser, index, clock, and agent protocols | `core/domain` |
| `core/services/` | Curation, ingestion, knowledge, experience, capability, project, health, and audit policies | domain and ports |
| `runtime/` | Task resolver/classifier, retrieval orchestration, Context Compiler, execution packages, reflection | core services and ports |
| `adapters/storage/` | Canonical file repositories and version storage | core ports; filesystem libraries |
| `adapters/index/` | SQLite schema, FTS projection, rebuild and consistency checks | core ports; SQLAlchemy/SQLite |
| `adapters/agents/` | Manual handoff and future executor adapters | agent port |
| `providers/` | Manual, deterministic test, and optional real model adapters | provider ports |
| `parsers/` | File-type parsers returning neutral parsed documents | parser port |
| `backend/` | FastAPI dependency composition and endpoints | application/runtime public APIs |
| `frontend/` | React console using HTTP contracts | generated/shared API types only |
| `brain/` | canonical assets and staging | written only through repository services |
| `data/` | rebuildable SQLite database, local runtime state, logs | no canonical knowledge |

Business services cannot import `adapters`, `backend`, or concrete providers. Composition occurs in a single application factory.

## Storage model

Each canonical object is a human-readable YAML document with stable `id` and monotonically increasing `version`. Large bodies may use Markdown referenced from YAML. Raw bytes are immutable and stored below `brain/01_raw/` by SHA-256 fingerprint. Object history is append-only below `brain/99_system/history/<object-id>/`.

Canonical mutations use this transaction sequence:

1. validate the requested domain object;
2. acquire a local repository lock;
3. write the new canonical version atomically through a same-volume temporary file;
4. append an AuditEvent JSONL record containing before/after version and reason;
5. update the SQLite projection;
6. if projection update fails, keep the canonical write, mark index inconsistency, and allow rebuild.

SQLite stores searchable projections, FTS content, relation edges, task/job runtime state, and audit query projections. The `brain rebuild-index` operation recreates it from canonical files and audit logs.

## Ingestion flow

```text
capture immutable Raw
→ fingerprint/deduplicate
→ persist Source manifest
→ create Job
→ parse into neutral ParsedDocument
→ produce staged KnowledgeCandidate
→ match existing Knowledge
→ curator decision
→ canonical mutation + audit
→ index projection
```

Parsing or provider failure never deletes Raw or Source. The Job records the failed stage and can resume from that stage.

## Runtime flow

```text
request → project resolution → task classification
→ candidate retrieval → relevance scoring and veto evaluation
→ ContextPack → agent-neutral ExecutionPackage
→ ManualHandoffAdapter export → result/feedback
→ staged reflection candidates → curator → canonical updates
```

Context selection has type-specific budgets and records why each item was included. Veto Rules are included ahead of optional Knowledge. Full-brain concatenation is forbidden.

## Extension seams

- repository protocols allow alternative file layouts without changing services;
- projection/index protocols allow later vector or graph indexes;
- provider protocols allow additional LLM, embedding, transcription, and OCR implementations;
- agent protocols allow Codex, Cursor, or other executors without core changes;
- parser registry supports new media types;
- UI consumes stable APIs and can be replaced independently.

No extension seam is implemented as a distributed service in V1.
