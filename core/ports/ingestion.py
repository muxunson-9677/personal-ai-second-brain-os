from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

from pydantic import Field, NonNegativeInt

from core.domain.common import StrictModel
from core.domain.curation import CurationRecord
from core.domain.knowledge import Knowledge


class ParsedDocument(StrictModel):
    title: str = Field(min_length=1)
    text: str
    mime_type: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)
    keywords: list[str] = Field(default_factory=list)


class RawArtifact(StrictModel):
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    local_path: str = Field(min_length=1)
    size: NonNegativeInt
    deduplicated: bool = False


class URLFetchResult(StrictModel):
    content: bytes
    original_name: str = Field(min_length=1)
    mime_type: str = Field(min_length=1)
    final_url: str = Field(min_length=1)


class DocumentParser(Protocol):
    def supports(self, mime_type: str, suffix: str) -> bool: ...

    def parse(self, content: bytes, *, source_name: str) -> ParsedDocument: ...


class ParserSelector(Protocol):
    def select(self, mime_type: str, suffix: str) -> DocumentParser: ...


class RawStore(Protocol):
    def capture(
        self, content: bytes, *, original_name: str, category: str
    ) -> RawArtifact: ...

    def read(self, local_path: str) -> bytes: ...


class StagingStore(Protocol):
    def put(self, candidate: Knowledge) -> Path: ...

    def get(self, candidate_id: str) -> Knowledge: ...

    def list(self) -> list[Knowledge]: ...

    def record_decision(self, record: CurationRecord, *, resolve: bool) -> None: ...

    def decision_records(self) -> list[CurationRecord]: ...


class URLFetcher(Protocol):
    def fetch(self, url: str) -> URLFetchResult: ...
