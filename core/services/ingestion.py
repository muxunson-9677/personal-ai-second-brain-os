import configparser
import hashlib
import mimetypes
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from pydantic import Field

from core.domain.common import Provenance, StrictModel, utc_now
from core.domain.ids import JobId, KnowledgeId, SourceId, new_id
from core.domain.knowledge import Knowledge, KnowledgeStatus, KnowledgeType
from core.domain.runtime import Job, JobStage, JobState
from core.domain.source import (
    AcquisitionDetails,
    Source,
    SourceProcessingStatus,
    SourceStatus,
    SourceType,
)
from core.ports.ingestion import ParserSelector, RawStore, StagingStore, URLFetcher
from core.ports.repositories import JobRepository, SourceRepository

_SECRET_PATTERN = re.compile(r"\b(?:sk|pk|api)[-_][A-Za-z0-9_-]{6,}\b", re.IGNORECASE)


class IngestionResult(StrictModel):
    source_id: SourceId
    job_id: JobId
    candidate_ids: list[KnowledgeId] = Field(default_factory=list)
    status: JobState
    deduplicated: bool


class IngestionFailedError(RuntimeError):
    def __init__(self, source_id: str, job_id: str) -> None:
        self.source_id = source_id
        self.job_id = job_id
        super().__init__(
            f"ingestion failed for source {source_id}; retry job {job_id}"
        )


class URLFetcherNotConfiguredError(RuntimeError):
    pass


class IngestionService:
    def __init__(
        self,
        *,
        source_repository: SourceRepository,
        job_repository: JobRepository,
        raw_store: RawStore,
        staging_store: StagingStore,
        parser_registry: ParserSelector,
        url_fetcher: URLFetcher | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.source_repository = source_repository
        self.job_repository = job_repository
        self.raw_store = raw_store
        self.staging_store = staging_store
        self.parser_registry = parser_registry
        self.url_fetcher = url_fetcher
        self.clock = clock

    def ingest_file(self, path: Path) -> IngestionResult:
        content = path.read_bytes()
        mime_type = self._mime_type(path)
        return self._ingest_bytes(
            content,
            original_name=path.name,
            mime_type=mime_type,
            source_type=self._source_type(path),
            source_uri=str(path.resolve()),
            acquisition_method="local_file",
            category="documents",
        )

    def ingest_folder(self, path: Path) -> IngestionResult:
        if not path.is_dir():
            raise ValueError(f"folder does not exist: {path}")
        manifest = self._directory_manifest(path, include_repository_metadata=False)
        return self._ingest_bytes(
            manifest.encode("utf-8"),
            original_name=f"{path.name}-folder.md",
            mime_type="text/markdown",
            source_type=SourceType.FOLDER,
            source_uri=str(path.resolve()),
            acquisition_method="local_folder",
            category="documents",
        )

    def ingest_repository(self, path: Path) -> IngestionResult:
        if not (path / ".git").is_dir():
            raise ValueError(f"not a Git repository: {path}")
        manifest = self._directory_manifest(path, include_repository_metadata=True)
        return self._ingest_bytes(
            manifest.encode("utf-8"),
            original_name=f"{path.name}-repository.md",
            mime_type="text/markdown",
            source_type=SourceType.REPOSITORY,
            source_uri=str(path.resolve()),
            acquisition_method="git_repository",
            category="repositories",
        )

    def ingest_url(self, url: str) -> IngestionResult:
        if self.url_fetcher is None:
            raise URLFetcherNotConfiguredError("URL fetcher is not configured")
        fetched = self.url_fetcher.fetch(url)
        return self._ingest_bytes(
            fetched.content,
            original_name=fetched.original_name,
            mime_type=fetched.mime_type,
            source_type=SourceType.URL,
            source_uri=fetched.final_url,
            acquisition_method="url_fetcher",
            category="articles",
        )

    def retry(self, job_id: str) -> IngestionResult:
        job = self.job_repository.get(job_id)
        if job.source_id is None:
            raise ValueError("ingestion Job has no Source")
        if job.state not in {JobState.FAILED, JobState.PARTIAL}:
            raise ValueError("only failed or partial ingestion Jobs can be retried")
        source = self.source_repository.get(job.source_id)
        content = self.raw_store.read(source.local_path)
        retry_job = job.model_copy(update={"attempts": job.attempts + 1})
        return self._process(source, retry_job, content)

    def _ingest_bytes(
        self,
        content: bytes,
        *,
        original_name: str,
        mime_type: str,
        source_type: SourceType,
        source_uri: str,
        acquisition_method: str,
        category: str,
    ) -> IngestionResult:
        artifact = self.raw_store.capture(
            content, original_name=original_name, category=category
        )
        existing = next(
            (
                source
                for source in self.source_repository.list()
                if source.content_hash == artifact.content_hash
            ),
            None,
        )
        if existing is not None:
            job = next(
                job
                for job in self.job_repository.list()
                if job.source_id == existing.id
            )
            candidate_ids = [
                candidate.id
                for candidate in self.staging_store.list()
                if existing.id in candidate.sources
            ]
            return IngestionResult(
                source_id=existing.id,
                job_id=job.id,
                candidate_ids=candidate_ids,
                status=job.state,
                deduplicated=True,
            )

        now = self.clock()
        source = Source(
            id=new_id("src"),
            type=source_type,
            title=Path(original_name).stem or original_name,
            source_uri=source_uri,
            local_path=artifact.local_path,
            ingested_at=now,
            content_hash=artifact.content_hash,
            mime_type=mime_type,
            processing=SourceProcessingStatus(),
            acquisition=AcquisitionDetails(
                method=acquisition_method,
                original_source=source_uri,
            ),
            status=SourceStatus.ACTIVE,
            created_at=now,
            updated_at=now,
            provenance=Provenance(actor="user", reason="ingest source"),
        )
        persisted_source = self.source_repository.create(
            source, actor="user", reason="capture Raw and Source manifest"
        )
        job = Job(
            id=new_id("job"),
            kind="ingestion",
            source_id=persisted_source.id,
            stage=JobStage.PARSE,
            state=JobState.PENDING,
            attempts=1,
            retryable=True,
            status="active",
            created_at=now,
            updated_at=now,
            provenance=Provenance(
                actor="system", source_ids=[persisted_source.id], reason="start ingestion"
            ),
        )
        persisted_job = self.job_repository.create(
            job, actor="system", reason="start ingestion Job"
        )
        return self._process(persisted_source, persisted_job, content)

    def _process(
        self, source: Source, job: Job, content: bytes
    ) -> IngestionResult:
        try:
            parser = self.parser_registry.select(
                source.mime_type, Path(source.local_path).suffix
            )
            parsed = parser.parse(content, source_name=Path(source.local_path).name)
        except Exception as error:
            failed = job.model_copy(
                update={
                    "version": job.version + 1,
                    "updated_at": self.clock(),
                    "stage": JobStage.PARSE,
                    "state": JobState.FAILED,
                    "retryable": True,
                    "last_error": self._redact_error(error),
                    "status": "active",
                }
            )
            self.job_repository.update(
                failed, actor="system", reason="parser failed; Raw remains retryable"
            )
            raise IngestionFailedError(source.id, job.id) from error

        now = self.clock()
        candidate_ids: list[str] = []
        if parsed.text.strip():
            normalized_summary = " ".join(parsed.text.split())[:280]
            candidate = Knowledge(
                id=new_id("knw"),
                type=KnowledgeType.REFERENCE,
                title=parsed.title,
                summary=normalized_summary,
                body=parsed.text,
                keywords=parsed.keywords,
                sources=[source.id],
                confidence=0.5,
                status=KnowledgeStatus.CANDIDATE,
                created_at=now,
                updated_at=now,
                provenance=Provenance(
                    actor="system",
                    source_ids=[source.id],
                    reason="deterministic parsed candidate; requires curation",
                ),
            )
            self.staging_store.put(candidate)
            candidate_ids.append(candidate.id)

        updated_source = source.model_copy(
            update={
                "version": source.version + 1,
                "updated_at": now,
                "title": parsed.title,
                "processing": SourceProcessingStatus(
                    parsed=True,
                    indexed=False,
                    knowledge_extracted=bool(candidate_ids),
                ),
            }
        )
        self.source_repository.update(
            updated_source, actor="system", reason="parse Source and stage candidates"
        )
        completed_job = job.model_copy(
            update={
                "version": job.version + 1,
                "updated_at": now,
                "stage": JobStage.INDEX,
                "state": JobState.COMPLETED,
                "retryable": False,
                "last_error": "",
                "output_ids": candidate_ids,
                "status": "completed",
            }
        )
        self.job_repository.update(
            completed_job, actor="system", reason="ingestion completed"
        )
        return IngestionResult(
            source_id=source.id,
            job_id=job.id,
            candidate_ids=candidate_ids,
            status=JobState.COMPLETED,
            deduplicated=False,
        )

    @staticmethod
    def _mime_type(path: Path) -> str:
        if path.suffix.lower() in {".md", ".markdown"}:
            return "text/markdown"
        return mimetypes.guess_type(path.name)[0] or "application/octet-stream"

    @staticmethod
    def _source_type(path: Path) -> SourceType:
        if path.suffix.lower() == ".pdf":
            return SourceType.PDF
        return SourceType.NOTE

    @staticmethod
    def _redact_error(error: Exception) -> str:
        return _SECRET_PATTERN.sub("[REDACTED]", str(error))[:500]

    @staticmethod
    def _directory_manifest(
        path: Path, *, include_repository_metadata: bool
    ) -> str:
        files = sorted(
            (
                file
                for file in path.rglob("*")
                if file.is_file() and ".git" not in file.relative_to(path).parts
            ),
            key=lambda file: file.relative_to(path).as_posix(),
        )
        lines = [f"# {'Git Repository' if include_repository_metadata else 'Folder'}: {path.name}", ""]
        if include_repository_metadata:
            config_path = path / ".git" / "config"
            if config_path.exists():
                parser = configparser.ConfigParser()
                parser.read(config_path, encoding="utf-8")
                remote_section = 'remote "origin"'
                if parser.has_option(remote_section, "url"):
                    lines.extend(
                        [f"Origin: {parser.get(remote_section, 'url')}", ""]
                    )
        lines.extend(["## Files", ""])
        for file in files:
            content = file.read_bytes()
            relative = file.relative_to(path).as_posix()
            fingerprint = hashlib.sha256(content).hexdigest()
            lines.append(
                f"- {relative} | size={len(content)} | sha256={fingerprint}"
            )
        if include_repository_metadata:
            readme = next(
                (
                    file
                    for file in files
                    if file.name.lower() in {"readme", "readme.md", "readme.txt"}
                ),
                None,
            )
            if readme is not None:
                lines.extend(
                    ["", "## README", "", readme.read_text(encoding="utf-8")]
                )
        return "\n".join(lines) + "\n"
