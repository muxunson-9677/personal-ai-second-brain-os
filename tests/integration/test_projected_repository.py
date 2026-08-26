from datetime import datetime
from pathlib import Path

import pytest

from adapters.index.projected_repository import ProjectedRepository, ProjectionUpdateError
from adapters.index.sqlite import SQLiteProjection
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.layout import CanonicalLayout
from adapters.storage.repositories import YamlFileRepository
from core.domain.audit import AuditAction
from core.domain.common import Provenance
from core.domain.source import Source, SourceStatus, SourceType


def make_source(fixed_time: datetime) -> Source:
    return Source(
        id="src_0123456789abcdef0123456789abcdef",
        type=SourceType.ARTICLE,
        title="Canonical survives projection failure",
        local_path="brain/01_raw/articles/hash/article.md",
        ingested_at=fixed_time,
        content_hash="a" * 64,
        mime_type="text/markdown",
        status=SourceStatus.ACTIVE,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=Provenance(actor="user", reason="ingest"),
    )


class FailingProjection:
    def project(self, item: object) -> None:
        raise RuntimeError("projection offline")


def test_projection_failure_is_reported_after_canonical_and_audit_succeed(
    tmp_path: Path, fixed_time: datetime
) -> None:
    layout = CanonicalLayout(tmp_path / "brain")
    audit = JsonlAuditRepository(tmp_path / "brain" / "99_system" / "audit")
    canonical = YamlFileRepository(Source, layout, audit, clock=lambda: fixed_time)
    repository = ProjectedRepository(canonical, FailingProjection())
    item = make_source(fixed_time)

    with pytest.raises(ProjectionUpdateError, match=item.id):
        repository.create(item, actor="user", reason="ingest")

    assert canonical.get(item.id) == item
    assert [event.action for event in audit.query(object_id=item.id)] == [
        AuditAction.CREATE
    ]

    repaired = SQLiteProjection(tmp_path / "data" / "brain.sqlite")
    repaired.rebuild(canonical.list())
    assert repaired.check_consistency(canonical.list()) == []
