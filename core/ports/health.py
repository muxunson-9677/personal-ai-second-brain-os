from typing import Protocol

from pydantic import Field

from core.domain.common import StrictModel
from core.domain.source import Source


class HealthProbeSnapshot(StrictModel):
    duplicate_ids: list[str] = Field(default_factory=list)
    knowledge_without_source_ids: list[str] = Field(default_factory=list)
    staging_candidate_ids: list[str] = Field(default_factory=list)
    reflection_experience_ids: list[str] = Field(default_factory=list)
    history_versions: dict[str, list[int]] = Field(default_factory=dict)
    invalid_history_paths: list[str] = Field(default_factory=list)
    malformed_paths: list[str] = Field(default_factory=list)


class HealthProbe(Protocol):
    def scan(self) -> HealthProbeSnapshot: ...

    def raw_digest(self, source: Source) -> str | None: ...

    def history_digest(self, object_id: str, version: int) -> str | None: ...
