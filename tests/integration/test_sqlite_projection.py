import hashlib
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import update

from adapters.index.sqlite import SQLiteProjection
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.layout import CanonicalLayout
from adapters.storage.repositories import YamlFileRepository
from core.domain.common import Provenance
from core.domain.knowledge import Knowledge, KnowledgeStatus, KnowledgeType
from core.domain.project import RiskLevel, Task, TaskStatus
from core.domain.runtime import Job, JobStage, JobState
from core.domain.source import Source, SourceStatus, SourceType


def make_objects(fixed_time: datetime) -> list[Source | Knowledge | Task | Job]:
    provenance = Provenance(actor="user", reason="projection fixture")
    source = Source(
        id="src_0123456789abcdef0123456789abcdef",
        type=SourceType.ARTICLE,
        title="Agent context article",
        local_path="brain/01_raw/articles/hash/article.md",
        ingested_at=fixed_time,
        content_hash="a" * 64,
        mime_type="text/markdown",
        status=SourceStatus.ACTIVE,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=provenance,
    )
    knowledge = Knowledge(
        id="knw_0123456789abcdef0123456789abcdef",
        type=KnowledgeType.CONCEPT,
        title="上下文工程",
        summary="选择与任务相关的信息",
        body="上下文编译器必须筛选，而不是拼接整个知识库。",
        domains=["AI", "Agent"],
        keywords=["context", "相关性"],
        sources=[source.id],
        confidence=0.91,
        status=KnowledgeStatus.VERIFIED,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=Provenance(
            actor="user", source_ids=[source.id], reason="curated"
        ),
    )
    task = Task(
        id="task_0123456789abcdef0123456789abcdef",
        request="Continue Second Brain",
        project_id="prj_0123456789abcdef0123456789abcdef",
        task_type="project_resume",
        goal="Restore project context",
        risk_level=RiskLevel.LOW,
        status=TaskStatus.PENDING,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=provenance,
    )
    job = Job(
        id="job_0123456789abcdef0123456789abcdef",
        kind="ingestion",
        source_id=source.id,
        stage=JobStage.INDEX,
        state=JobState.COMPLETED,
        attempts=1,
        retryable=False,
        output_ids=[knowledge.id],
        status="completed",
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=provenance,
    )
    return [source, knowledge, task, job]


def file_hashes(root: Path) -> dict[str, str]:
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*.yaml"))
    }


def test_projection_database_can_be_deleted_and_rebuilt_from_canonical_files(
    tmp_path: Path, fixed_time: datetime
) -> None:
    objects = make_objects(fixed_time)
    source, knowledge, task, job = objects
    layout = CanonicalLayout(tmp_path / "brain")
    audit = JsonlAuditRepository(tmp_path / "brain" / "99_system" / "audit")
    repositories = [
        YamlFileRepository(Source, layout, audit, clock=lambda: fixed_time),
        YamlFileRepository(Knowledge, layout, audit, clock=lambda: fixed_time),
        YamlFileRepository(Task, layout, audit, clock=lambda: fixed_time),
        YamlFileRepository(Job, layout, audit, clock=lambda: fixed_time),
    ]
    for repository, item in zip(repositories, objects, strict=True):
        repository.create(item, actor="user", reason="fixture")
    canonical_objects = [item for repository in repositories for item in repository.list()]
    before_hashes = file_hashes(tmp_path / "brain")
    database = tmp_path / "data" / "brain.sqlite"
    projection = SQLiteProjection(database)

    projection.rebuild(canonical_objects)
    first_snapshot = projection.snapshot()
    projection.close()
    database.unlink()

    rebuilt = SQLiteProjection(database)
    rebuilt.rebuild(canonical_objects)

    assert rebuilt.snapshot() == first_snapshot
    assert {record["object_id"] for record in rebuilt.snapshot()} == {
        source.id,
        knowledge.id,
        task.id,
        job.id,
    }
    assert file_hashes(tmp_path / "brain") == before_hashes
    assert rebuilt.check_consistency(canonical_objects) == []
    rebuilt.close()


def test_search_supports_unicode_filters_snippets_and_safe_limits(
    tmp_path: Path, fixed_time: datetime
) -> None:
    objects = make_objects(fixed_time)
    projection = SQLiteProjection(tmp_path / "brain.sqlite")
    projection.rebuild(objects)

    chinese_hits = projection.search("上下文", object_types={"knowledge"})
    project_hits = projection.search(
        "project",
        project_id="prj_0123456789abcdef0123456789abcdef",
    )

    assert [hit.object_id for hit in chinese_hits] == [objects[1].id]
    assert chinese_hits[0].title == "上下文工程"
    assert "上下文" in chinese_hits[0].snippet
    assert [hit.object_id for hit in project_hits] == [objects[2].id]
    assert projection.search("context", limit=1)
    assert projection.search("' OR 1=1 --") == []

    with pytest.raises(ValueError, match="query"):
        projection.search("   ")
    with pytest.raises(ValueError, match="limit"):
        projection.search("context", limit=0)
    with pytest.raises(ValueError, match="limit"):
        projection.search("context", limit=101)


def test_consistency_reports_missing_stale_orphan_and_fts_drift(
    tmp_path: Path, fixed_time: datetime
) -> None:
    objects = make_objects(fixed_time)
    source, knowledge, task, job = objects
    projection = SQLiteProjection(tmp_path / "brain.sqlite")
    projection.rebuild(objects)

    projection.remove(source.id)
    with projection.engine.begin() as connection:
        connection.execute(
            update(projection.object_index)
            .where(projection.object_index.c.object_id == knowledge.id)
            .values(version=99)
        )
        connection.exec_driver_sql(
            "DELETE FROM object_fts WHERE object_id = ?", (task.id,)
        )
        connection.exec_driver_sql(
            "INSERT INTO object_fts(object_id, title, body, keywords) VALUES (?, ?, ?, ?)",
            (
                "knw_abcdef0123456789abcdef0123456789",
                "orphan FTS",
                "no object row",
                "orphan",
            ),
        )
    orphan = job.model_copy(
        update={"id": "job_abcdef0123456789abcdef0123456789"}
    )
    projection.project(orphan)

    issues = projection.check_consistency(objects)
    issue_pairs = {(issue.object_id, issue.kind.value) for issue in issues}

    assert (source.id, "missing") in issue_pairs
    assert (knowledge.id, "stale") in issue_pairs
    assert (task.id, "fts_missing") in issue_pairs
    assert (orphan.id, "orphan") in issue_pairs
    assert ("knw_abcdef0123456789abcdef0123456789", "orphan") in issue_pairs

    projection.rebuild(objects)
    assert projection.check_consistency(objects) == []
