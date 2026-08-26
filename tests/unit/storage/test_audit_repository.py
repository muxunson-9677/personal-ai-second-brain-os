from datetime import datetime
from pathlib import Path

import pytest

from adapters.storage.audit import AuditLogCorruptionError, JsonlAuditRepository
from core.domain.audit import AuditAction, AuditEvent, AuditOutcome
from core.domain.common import Provenance


def make_event(
    fixed_time: datetime,
    *,
    event_id: str = "audit_0123456789abcdef0123456789abcdef",
    object_id: str = "knw_0123456789abcdef0123456789abcdef",
    action: AuditAction = AuditAction.UPDATE,
    correlation_id: str = "corr-one",
) -> AuditEvent:
    return AuditEvent(
        id=event_id,
        actor="用户",
        action=action,
        object_type="knowledge",
        object_id=object_id,
        reason="修正来源",
        before_version=1,
        after_version=2,
        before_hash="a" * 64,
        after_hash="b" * 64,
        outcome=AuditOutcome.SUCCEEDED,
        correlation_id=correlation_id,
        status="recorded",
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=Provenance(actor="用户", reason="修正来源"),
    )


def test_audit_repository_appends_utf8_jsonl_and_queries_filters(
    tmp_path: Path, fixed_time: datetime
) -> None:
    repository = JsonlAuditRepository(tmp_path / "audit")
    first = make_event(fixed_time)
    second = make_event(
        fixed_time,
        event_id="audit_abcdef0123456789abcdef0123456789",
        object_id="src_0123456789abcdef0123456789abcdef",
        action=AuditAction.CREATE,
        correlation_id="corr-two",
    )

    repository.append(first)
    repository.append(second)

    assert repository.query() == [first, second]
    assert repository.query(object_id=first.object_id) == [first]
    assert repository.query(correlation_id="corr-two") == [second]
    assert repository.query(action=AuditAction.CREATE) == [second]
    assert "用户" in (tmp_path / "audit" / "2026-08-26.jsonl").read_text(
        encoding="utf-8"
    )


def test_audit_repository_reports_malformed_line_without_echoing_content(
    tmp_path: Path, fixed_time: datetime
) -> None:
    repository = JsonlAuditRepository(tmp_path / "audit")
    repository.append(make_event(fixed_time))
    path = tmp_path / "audit" / "2026-08-26.jsonl"
    with path.open("a", encoding="utf-8") as stream:
        stream.write('{"secret":"secret-value"\n')

    with pytest.raises(AuditLogCorruptionError) as error:
        repository.query()

    assert "secret-value" not in str(error.value)
    assert "line 2" in str(error.value)
