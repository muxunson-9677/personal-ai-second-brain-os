from enum import StrEnum

from pydantic import Field, model_validator

from core.domain.common import DomainObject, StrictModel
from core.domain.ids import (
    DecisionId,
    ExperienceId,
    ProjectId,
    RuleId,
    TaskId,
)


class ExperienceType(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"
    ERROR = "error"
    INCIDENT = "incident"
    EXPERIMENT = "experiment"
    FEEDBACK = "feedback"
    LESSON = "lesson"
    POSTMORTEM = "postmortem"
    OBSERVATION = "observation"
    PREFERENCE = "preference"
    CONSTRAINT = "constraint"


class Impact(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class VerificationRecord(StrictModel):
    status: str = Field(min_length=1)
    evidence: list[str] = Field(default_factory=list)


class Experience(DomainObject):
    id: ExperienceId
    type: ExperienceType
    title: str = Field(min_length=1)
    project_id: ProjectId | None = None
    task_id: TaskId | None = None
    context: str = Field(min_length=1)
    expected: str = ""
    actual: str = ""
    impact: Impact = Impact.LOW
    root_causes: list[str] = Field(default_factory=list)
    resolution: str = ""
    verification: VerificationRecord | None = None
    lessons: list[str] = Field(default_factory=list)
    prevention_rule_ids: list[RuleId] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    status: str = "active"

    @model_validator(mode="after")
    def require_expected_and_actual_for_failures(self) -> "Experience":
        if self.type in {ExperienceType.FAILURE, ExperienceType.ERROR, ExperienceType.INCIDENT}:
            if not self.expected or not self.actual:
                raise ValueError("failure-like Experience requires expected and actual")
        return self


class DecisionStatus(StrEnum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    REVERSED = "reversed"


class Decision(DomainObject):
    id: DecisionId
    project_id: ProjectId
    question: str = Field(min_length=1)
    decision: str = Field(min_length=1)
    reasons: list[str] = Field(min_length=1)
    alternatives: list[str] = Field(default_factory=list)
    rejected_because: list[str] = Field(default_factory=list)
    status: DecisionStatus = DecisionStatus.ACTIVE
    superseded_by: DecisionId | None = None

    @model_validator(mode="after")
    def require_successor_when_superseded(self) -> "Decision":
        if self.status is DecisionStatus.SUPERSEDED and self.superseded_by is None:
            raise ValueError("superseded Decision requires superseded_by")
        return self
