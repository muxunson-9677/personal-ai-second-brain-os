from datetime import UTC, datetime

from core.ports.index import (
    IndexIssue,
    IndexIssueKind,
    IndexProjection,
    SearchHit,
)


def test_search_hit_is_storage_neutral() -> None:
    hit = SearchHit(
        object_id="knw_0123456789abcdef0123456789abcdef",
        object_type="knowledge",
        version=2,
        title="Context engineering",
        snippet="Select relevant context",
        score=1.25,
        updated_at=datetime(2026, 8, 26, tzinfo=UTC),
    )

    assert hit.object_type == "knowledge"
    assert not hasattr(hit, "sqlite_rowid")


def test_index_issue_kinds_cover_projection_drift() -> None:
    assert set(IndexIssueKind) == {
        IndexIssueKind.MISSING,
        IndexIssueKind.STALE,
        IndexIssueKind.ORPHAN,
        IndexIssueKind.FTS_MISSING,
    }
    issue = IndexIssue(
        kind=IndexIssueKind.STALE,
        object_id="src_0123456789abcdef0123456789abcdef",
        detail="version/hash mismatch",
    )

    assert issue.kind is IndexIssueKind.STALE


def test_projection_protocol_exposes_rebuild_search_and_consistency() -> None:
    assert {
        "project",
        "remove",
        "rebuild",
        "search",
        "check_consistency",
    } <= set(IndexProjection.__dict__)
