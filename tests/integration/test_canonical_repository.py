from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.layout import CanonicalLayout
from adapters.storage.repositories import (
    AuditFailureError,
    ObjectAlreadyExistsError,
    ObjectNotFoundError,
    VersionConflictError,
    YamlFileRepository,
)
from core.domain.audit import AuditAction, AuditEvent
from core.domain.common import Provenance
from core.domain.knowledge import Knowledge, KnowledgeStatus, KnowledgeType
from core.domain.source import Source, SourceStatus, SourceType


def source(fixed_time: datetime, *, version: int = 1, title: str = "Article") -> Source:
    return Source(
        id="src_0123456789abcdef0123456789abcdef",
        version=version,
        type=SourceType.ARTICLE,
        title=title,
        local_path="brain/01_raw/articles/hash/article.md",
        ingested_at=fixed_time,
        content_hash="a" * 64,
        mime_type="text/markdown",
        status=SourceStatus.ACTIVE,
        created_at=fixed_time,
        updated_at=fixed_time + timedelta(seconds=version - 1),
        provenance=Provenance(actor="user", reason=f"source v{version}"),
    )


def test_repository_create_update_history_restore_and_audit(
    tmp_path: Path, fixed_time: datetime
) -> None:
    layout = CanonicalLayout(tmp_path / "brain")
    audit = JsonlAuditRepository(tmp_path / "brain" / "99_system" / "audit")
    clock_values = iter(
        [fixed_time, fixed_time + timedelta(seconds=1), fixed_time + timedelta(seconds=2)]
    )
    repository = YamlFileRepository(Source, layout, audit, clock=lambda: next(clock_values))
    first = source(fixed_time)

    assert repository.create(first, actor="user", reason="ingest") == first
    assert repository.get(first.id) == first
    assert repository.list() == [first]
    assert layout.history_path(first.id, 1).exists()

    with pytest.raises(ObjectAlreadyExistsError):
        repository.create(first, actor="user", reason="duplicate")

    second = source(fixed_time, version=2, title="Updated article")
    repository.update(second, actor="user", reason="correct title")

    assert repository.get(first.id).title == "Updated article"
    assert [item.version for item in repository.history(first.id)] == [1, 2]

    restored = repository.restore(
        first.id, 1, actor="user", reason="restore original title"
    )

    assert restored.version == 3
    assert restored.title == "Article"
    assert repository.get(first.id) == restored
    assert [item.version for item in repository.history(first.id)] == [1, 2, 3]
    events = audit.query(object_id=first.id)
    assert [event.action for event in events] == [
        AuditAction.CREATE,
        AuditAction.UPDATE,
        AuditAction.ROLLBACK,
    ]
    assert events[1].before_hash != events[1].after_hash


def test_repository_rejects_nonsequential_versions_without_changing_current(
    tmp_path: Path, fixed_time: datetime
) -> None:
    layout = CanonicalLayout(tmp_path / "brain")
    audit = JsonlAuditRepository(tmp_path / "brain" / "99_system" / "audit")
    repository = YamlFileRepository(Source, layout, audit, clock=lambda: fixed_time)
    first = source(fixed_time)
    repository.create(first, actor="user", reason="ingest")

    with pytest.raises(VersionConflictError):
        repository.update(
            source(fixed_time, version=3), actor="user", reason="skip a version"
        )

    assert repository.get(first.id) == first
    assert [item.version for item in repository.history(first.id)] == [1]


def test_repositories_keep_model_collections_isolated(
    tmp_path: Path, fixed_time: datetime
) -> None:
    layout = CanonicalLayout(tmp_path / "brain")
    audit = JsonlAuditRepository(tmp_path / "brain" / "99_system" / "audit")
    source_repository = YamlFileRepository(Source, layout, audit, clock=lambda: fixed_time)
    knowledge_repository = YamlFileRepository(
        Knowledge, layout, audit, clock=lambda: fixed_time
    )
    source_item = source(fixed_time)
    knowledge = Knowledge(
        id="knw_0123456789abcdef0123456789abcdef",
        type=KnowledgeType.CONCEPT,
        title="Context",
        summary="Relevant context",
        body="Select relevant context.",
        sources=[source_item.id],
        confidence=0.9,
        status=KnowledgeStatus.VERIFIED,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=Provenance(
            actor="user", source_ids=[source_item.id], reason="curated"
        ),
    )

    source_repository.create(source_item, actor="user", reason="ingest")
    knowledge_repository.create(knowledge, actor="user", reason="curate")

    assert source_repository.list() == [source_item]
    assert knowledge_repository.list() == [knowledge]


class FailingAuditRepository:
    def append(self, event: AuditEvent) -> None:
        raise OSError("disk unavailable")

    def query(self, **filters: object) -> list[AuditEvent]:
        return []


def test_audit_failure_rolls_back_new_canonical_and_history_files(
    tmp_path: Path, fixed_time: datetime
) -> None:
    layout = CanonicalLayout(tmp_path / "brain")
    repository = YamlFileRepository(
        Source, layout, FailingAuditRepository(), clock=lambda: fixed_time
    )
    item = source(fixed_time)

    with pytest.raises(AuditFailureError):
        repository.create(item, actor="user", reason="ingest")

    with pytest.raises(ObjectNotFoundError):
        repository.get(item.id)
    assert not layout.history_path(item.id, 1).exists()


def test_audit_failure_restores_previous_current_version(
    tmp_path: Path, fixed_time: datetime
) -> None:
    layout = CanonicalLayout(tmp_path / "brain")
    working_audit = JsonlAuditRepository(tmp_path / "brain" / "99_system" / "audit")
    repository = YamlFileRepository(Source, layout, working_audit, clock=lambda: fixed_time)
    first = source(fixed_time)
    repository.create(first, actor="user", reason="ingest")
    repository.audit_repository = FailingAuditRepository()

    with pytest.raises(AuditFailureError):
        repository.update(
            source(fixed_time, version=2, title="Must roll back"),
            actor="user",
            reason="update",
        )

    assert repository.get(first.id) == first
    assert [item.version for item in repository.history(first.id)] == [1]
