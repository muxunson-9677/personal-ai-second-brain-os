from enum import StrEnum

from pydantic import Field

from core.domain.common import StrictModel


class HealthStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"


class HealthSeverity(StrEnum):
    WARNING = "warning"
    ERROR = "error"


class HealthIssue(StrictModel):
    kind: str = Field(min_length=1)
    severity: HealthSeverity
    detail: str = Field(min_length=1)
    object_id: str | None = None
    path: str | None = None


class HealthReport(StrictModel):
    status: HealthStatus
    issues: list[HealthIssue] = Field(default_factory=list)
    counts: dict[str, int]
