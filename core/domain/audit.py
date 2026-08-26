from enum import StrEnum

from pydantic import Field, PositiveInt

from core.domain.common import DomainObject
from core.domain.ids import AnyObjectId, AuditId


class AuditAction(StrEnum):
    CREATE = "create"
    UPDATE = "update"
    ROLLBACK = "rollback"
    ARCHIVE = "archive"
    CURATE = "curate"


class AuditOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AuditEvent(DomainObject):
    id: AuditId
    actor: str = Field(min_length=1)
    action: AuditAction
    object_type: str = Field(min_length=1)
    object_id: AnyObjectId
    reason: str = Field(min_length=1)
    source_ids: list[AnyObjectId] = Field(default_factory=list)
    before_version: PositiveInt | None = None
    after_version: PositiveInt | None = None
    before_hash: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    after_hash: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    outcome: AuditOutcome
    correlation_id: str = Field(min_length=1)
    status: str = "recorded"
