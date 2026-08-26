from collections.abc import Iterable
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from pydantic import Field, PositiveInt

from core.domain.common import DomainObject, StrictModel
from core.domain.ids import AnyObjectId, ProjectId


class SearchHit(StrictModel):
    object_id: AnyObjectId
    object_type: str = Field(min_length=1)
    version: PositiveInt
    title: str
    snippet: str
    score: float
    project_id: ProjectId | None = None
    updated_at: datetime


class IndexIssueKind(StrEnum):
    MISSING = "missing"
    STALE = "stale"
    ORPHAN = "orphan"
    FTS_MISSING = "fts_missing"


class IndexIssue(StrictModel):
    kind: IndexIssueKind
    object_id: AnyObjectId
    detail: str = Field(min_length=1)


class IndexProjection(Protocol):
    def project(self, item: DomainObject) -> None: ...

    def remove(self, object_id: str) -> None: ...

    def rebuild(self, items: Iterable[DomainObject]) -> None: ...

    def search(
        self,
        query: str,
        *,
        limit: int = 20,
        object_types: set[str] | None = None,
        project_id: str | None = None,
    ) -> list[SearchHit]: ...

    def check_consistency(
        self, items: Iterable[DomainObject]
    ) -> list[IndexIssue]: ...
