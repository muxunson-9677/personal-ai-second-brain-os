from datetime import datetime
from pathlib import Path

import pytest

from adapters.index.projected_repository import ProjectedRepository
from adapters.index.sqlite import SQLiteProjection
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.layout import CanonicalLayout
from adapters.storage.raw import FileRawStore
from adapters.storage.repositories import YamlFileRepository
from adapters.storage.staging import FileStagingStore
from core.domain.knowledge import Knowledge
from core.domain.runtime import Job, JobState
from core.domain.source import Source
from core.ports.ingestion import ParsedDocument
from core.services.ingestion import IngestionFailedError, IngestionService
from parsers.registry import ParserRegistry
from parsers.pdf import PDFParser
from parsers.text import MarkdownParser, TextParser


def build_service(
    tmp_path: Path,
    fixed_time: datetime,
    parser_registry: ParserRegistry | None = None,
) -> tuple[
    IngestionService,
    YamlFileRepository[Source],
    YamlFileRepository[Job],
    FileStagingStore,
    SQLiteProjection,
]:
    brain = tmp_path / "brain"
    layout = CanonicalLayout(brain)
    audit = JsonlAuditRepository(brain / "99_system" / "audit")
    projection = SQLiteProjection(tmp_path / "data" / "brain.sqlite")
    source_canonical = YamlFileRepository(Source, layout, audit, clock=lambda: fixed_time)
    job_canonical = YamlFileRepository(Job, layout, audit, clock=lambda: fixed_time)
    sources = ProjectedRepository(source_canonical, projection)
    jobs = ProjectedRepository(job_canonical, projection)
    staging = FileStagingStore(brain)
    service = IngestionService(
        source_repository=sources,
        job_repository=jobs,
        raw_store=FileRawStore(brain),
        staging_store=staging,
        parser_registry=parser_registry
        or ParserRegistry([MarkdownParser(), TextParser(), PDFParser()]),
        clock=lambda: fixed_time,
    )
    return service, source_canonical, job_canonical, staging, projection


def test_markdown_ingestion_deduplicates_and_stages_without_canonical_knowledge(
    tmp_path: Path, fixed_time: datetime
) -> None:
    service, sources, jobs, staging, projection = build_service(tmp_path, fixed_time)
    article = tmp_path / "article.md"
    article.write_text(
        "# Agent Context\n\nRelevant context must be selected.", encoding="utf-8"
    )

    first = service.ingest_file(article)
    second = service.ingest_file(article)

    assert first.deduplicated is False
    assert second.deduplicated is True
    assert second.source_id == first.source_id
    assert second.job_id == first.job_id
    assert second.candidate_ids == first.candidate_ids
    assert len(sources.list()) == 1
    assert len(jobs.list()) == 1
    assert len(staging.list()) == 1
    candidate = staging.get(first.candidate_ids[0])
    assert candidate.sources == [first.source_id]
    assert candidate.status.value == "candidate"
    assert projection.search("Agent", object_types={"source"})[0].object_id == first.source_id
    assert (
        len(list((tmp_path / "brain" / "01_raw" / "documents").rglob("*.md")))
        == 1
    )
    canonical_knowledge = YamlFileRepository(
        Knowledge,
        CanonicalLayout(tmp_path / "brain"),
        JsonlAuditRepository(tmp_path / "brain" / "99_system" / "audit"),
        clock=lambda: fixed_time,
    )
    assert canonical_knowledge.list() == []


class FailingMarkdownParser:
    def supports(self, mime_type: str, suffix: str) -> bool:
        return suffix == ".md"

    def parse(self, content: bytes, *, source_name: str) -> ParsedDocument:
        raise RuntimeError("provider token sk-supersecret123 failed")


def test_parser_failure_retains_raw_source_and_retryable_job_then_resumes(
    tmp_path: Path, fixed_time: datetime
) -> None:
    service, sources, jobs, staging, _ = build_service(
        tmp_path, fixed_time, ParserRegistry([FailingMarkdownParser()])
    )
    article = tmp_path / "failure.md"
    article.write_text("# Recoverable\n\nRetry me.", encoding="utf-8")

    with pytest.raises(IngestionFailedError) as failure:
        service.ingest_file(article)

    assert len(sources.list()) == 1
    assert len(jobs.list()) == 1
    failed_job = jobs.get(failure.value.job_id)
    assert failed_job.state is JobState.FAILED
    assert failed_job.retryable is True
    assert "sk-supersecret123" not in failed_job.last_error
    assert "[REDACTED]" in failed_job.last_error
    source = sources.get(failure.value.source_id)
    assert FileRawStore(tmp_path / "brain").read(source.local_path)
    assert staging.list() == []

    service.parser_registry = ParserRegistry([MarkdownParser()])
    recovered = service.retry(failed_job.id)

    assert recovered.status is JobState.COMPLETED
    assert jobs.get(failed_job.id).attempts == 2
    assert len(staging.list()) == 1
