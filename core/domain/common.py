from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, field_validator, model_validator

from core.domain.ids import AnyObjectId


def utc_now() -> datetime:
    return datetime.now(UTC)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Provenance(StrictModel):
    actor: str = Field(min_length=1)
    source_ids: list[AnyObjectId] = Field(default_factory=list)
    reason: str = Field(min_length=1)


class Relation(StrictModel):
    type: str = Field(min_length=1)
    target: AnyObjectId
    metadata: dict[str, Any] = Field(default_factory=dict)


class DomainObject(StrictModel):
    id: str
    version: PositiveInt = 1
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    status: str
    provenance: Provenance

    @field_validator("created_at", "updated_at")
    @classmethod
    def require_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        if value.utcoffset().total_seconds() != 0:
            raise ValueError("timestamp must use UTC")
        return value

    @model_validator(mode="after")
    def require_ordered_timestamps(self) -> "DomainObject":
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be before created_at")
        return self
