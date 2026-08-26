from datetime import datetime
from enum import StrEnum

from pydantic import Field, model_validator

from core.domain.common import StrictModel
from core.domain.ids import CapabilityId, ExperienceId, ProjectId, SopId, TaskId


class ReflectionDisposition(StrEnum):
    SOP_CANDIDATE = "sop_candidate"
    SKILL_CANDIDATE = "skill_candidate"
    NO_PROMOTION = "no_promotion"


class ReflectionStatus(StrEnum):
    PENDING = "pending"
    RESOLVED = "resolved"


class ReflectionRecord(StrictModel):
    id: str = Field(pattern=r"^reflection_[0-9a-f]{32}$")
    experience_id: ExperienceId
    task_id: TaskId
    project_id: ProjectId
    disposition: ReflectionDisposition
    candidate_kind: str | None = None
    title: str = Field(min_length=1)
    suggested_steps: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    reason: str = Field(min_length=1)
    status: ReflectionStatus = ReflectionStatus.PENDING
    decision: str | None = None
    target_id: SopId | None = None
    linked_capability_ids: list[CapabilityId] = Field(default_factory=list)
    sop_linked_capability_ids: list[CapabilityId] = Field(default_factory=list)
    resolved_at: datetime | None = None
    created_at: datetime

    @model_validator(mode="after")
    def resolved_records_require_a_decision(self) -> "ReflectionRecord":
        if self.status is ReflectionStatus.RESOLVED:
            if self.decision is None or self.resolved_at is None:
                raise ValueError("resolved reflection requires decision and resolved_at")
        elif self.decision is not None or self.resolved_at is not None:
            raise ValueError("pending reflection cannot have resolution fields")
        return self


class ReflectionCurationOutcome(StrictModel):
    candidate_id: str
    decision: str
    target_id: SopId | None = None
    resolved: bool
