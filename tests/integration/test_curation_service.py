from datetime import datetime
from pathlib import Path

from adapters.index.projected_repository import ProjectedRepository
from adapters.index.sqlite import SQLiteProjection
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.layout import CanonicalLayout
from adapters.storage.repositories import YamlFileRepository
from adapters.storage.staging import FileStagingStore
from core.domain.audit import AuditAction
from core.domain.common import Provenance
from core.domain.curation import CuratorDecision
from core.domain.knowledge import ConflictState, Knowledge, KnowledgeStatus, KnowledgeType
from core.services.curation import CurationService, KnowledgeMatcher


def candidate(
    fixed_time: datetime,
    *,
    object_id: str,
    source_id: str,
    body: str,
) -> Knowledge:
    return Knowledge(
        id=object_id,
        type=KnowledgeType.CONCEPT,
        title="Context Engineering",
        summary=body,
        body=body,
        keywords=["context", "selection"],
        sources=[source_id],
        confidence=0.8,
        status=KnowledgeStatus.CANDIDATE,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=Provenance(
            actor="system", source_ids=[source_id], reason="staged"
        ),
    )


def build_curation(tmp_path: Path, fixed_time: datetime):
    brain = tmp_path / "brain"
    audit = JsonlAuditRepository(brain / "99_system" / "audit")
    canonical = YamlFileRepository(
        Knowledge, CanonicalLayout(brain), audit, clock=lambda: fixed_time
    )
    projection = SQLiteProjection(tmp_path / "data" / "brain.sqlite")
    knowledge = ProjectedRepository(canonical, projection)
    staging = FileStagingStore(brain)
    service = CurationService(
        knowledge_repository=knowledge,
        staging_store=staging,
        clock=lambda: fixed_time,
    )
    return service, canonical, staging, audit


def test_promote_merge_update_conflict_history_and_rollback(
    tmp_path: Path, fixed_time: datetime
) -> None:
    service, canonical, staging, audit = build_curation(tmp_path, fixed_time)
    first = candidate(
        fixed_time,
        object_id="knw_0123456789abcdef0123456789abcdef",
        source_id="src_0123456789abcdef0123456789abcdef",
        body="Select relevant context.",
    )
    staging.put(first)

    promoted = service.apply(
        first.id,
        CuratorDecision.PROMOTE,
        actor="user",
        reason="source-backed concept",
    )

    assert promoted.knowledge_id == first.id
    assert canonical.get(first.id).status is KnowledgeStatus.VERIFIED
    assert staging.list() == []

    second = candidate(
        fixed_time,
        object_id="knw_abcdef0123456789abcdef0123456789",
        source_id="src_abcdef0123456789abcdef0123456789",
        body="Select relevant project and task context.",
    )
    staging.put(second)
    assert (
        KnowledgeMatcher().recommend(second, canonical.list()).decision
        is CuratorDecision.ASK_USER
    )
    merged = service.apply(
        second.id,
        CuratorDecision.MERGE,
        target_id=first.id,
        actor="user",
        reason="same concept, additional source",
    )
    merged_knowledge = canonical.get(merged.knowledge_id)

    assert len(canonical.list()) == 1
    assert merged_knowledge.version == 2
    assert set(merged_knowledge.sources) == {first.sources[0], second.sources[0]}
    assert second.body in merged_knowledge.body

    third = candidate(
        fixed_time,
        object_id="knw_11111111111111111111111111111111",
        source_id="src_11111111111111111111111111111111",
        body="Do not select context; always send everything.",
    )
    staging.put(third)
    updated = service.apply(
        third.id,
        CuratorDecision.UPDATE,
        target_id=first.id,
        conflict=True,
        actor="user",
        reason="record conflicting source",
    )
    current = canonical.get(updated.knowledge_id)

    assert current.version == 3
    assert current.conflict_state is ConflictState.POTENTIAL
    assert current.body == third.body
    assert [item.version for item in canonical.history(first.id)] == [1, 2, 3]

    restored = canonical.restore(
        first.id, 1, actor="user", reason="rollback conflicting update"
    )
    assert restored.version == 4
    assert restored.body == first.body
    assert [event.action for event in audit.query(object_id=first.id)] == [
        AuditAction.CREATE,
        AuditAction.UPDATE,
        AuditAction.UPDATE,
        AuditAction.ROLLBACK,
    ]


def test_noncanonical_decisions_are_journaled_with_correct_staging_lifecycle(
    tmp_path: Path, fixed_time: datetime
) -> None:
    service, canonical, staging, _ = build_curation(tmp_path, fixed_time)
    decisions = [
        CuratorDecision.REJECT,
        CuratorDecision.KEEP,
        CuratorDecision.ASK_USER,
    ]
    candidates = [
        candidate(
            fixed_time,
            object_id=f"knw_{digit * 32}",
            source_id=f"src_{digit * 32}",
            body=f"Candidate {decision.value}",
        )
        for digit, decision in zip(("2", "3", "4"), decisions, strict=True)
    ]
    for item, decision in zip(candidates, decisions, strict=True):
        staging.put(item)
        service.apply(
            item.id,
            decision,
            actor="user",
            reason=f"choose {decision.value}",
        )

    assert canonical.list() == []
    assert [record.decision for record in staging.decision_records()] == decisions
    assert {item.id for item in staging.list()} == {candidates[1].id, candidates[2].id}
    assert (tmp_path / "brain" / "07_staging" / "resolved" / f"{candidates[0].id}.yaml").exists()
