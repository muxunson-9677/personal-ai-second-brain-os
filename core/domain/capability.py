from datetime import datetime
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Any

from pydantic import Field, field_validator, model_validator

from core.domain.common import DomainObject, StrictModel
from core.domain.ids import (
    AnyObjectId,
    CapabilityId,
    ExperienceId,
    KnowledgeId,
    RuleId,
    SkillId,
    SopId,
    ToolId,
)


class RuleSeverity(StrEnum):
    ADVISORY = "advisory"
    REQUIRED = "required"
    VETO = "veto"


class RuleTrigger(StrictModel):
    task_types: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)


class PreventionRule(DomainObject):
    id: RuleId
    name: str = Field(min_length=1)
    trigger: RuleTrigger
    conditions: dict[str, Any] = Field(default_factory=dict)
    rule: str = Field(min_length=1)
    severity: RuleSeverity
    origin_experience_id: ExperienceId
    verification_method: str = Field(min_length=1)
    importance: int = Field(default=5, ge=0, le=10)
    status: str = "active"


class SOP(DomainObject):
    id: SopId
    name: str = Field(min_length=1)
    purpose: str = Field(min_length=1)
    inputs: list[str] = Field(default_factory=list)
    steps: list[str] = Field(min_length=1)
    veto_rule_ids: list[RuleId] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(min_length=1)
    evidence: list[AnyObjectId] = Field(default_factory=list)
    status: str = "draft"


class SkillStatus(StrEnum):
    DRAFT = "draft"
    TESTED = "tested"
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    BLOCKED = "blocked"


class Skill(DomainObject):
    id: SkillId
    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    package_path: str = Field(min_length=1)
    sop_ids: list[SopId] = Field(default_factory=list)
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    required_tool_ids: list[ToolId] = Field(default_factory=list)
    test_paths: list[str] = Field(default_factory=list)
    eval_paths: list[str] = Field(default_factory=list)
    compatible_agent_capabilities: list[str] = Field(default_factory=list)
    evidence: list[AnyObjectId] = Field(default_factory=list)
    status: SkillStatus = SkillStatus.DRAFT

    @field_validator("package_path")
    @classmethod
    def require_relative_package_path(cls, value: str) -> str:
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("package_path must be a safe relative path")
        return value


class CapabilityMaturity(StrEnum):
    L0 = "L0"
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"
    L5 = "L5"


class CapabilityStatus(StrEnum):
    CANDIDATE = "candidate"
    ACTIVE = "active"
    VERIFIED = "verified"
    DEGRADED = "degraded"
    DEPRECATED = "deprecated"
    BLOCKED = "blocked"


class ExecutionMetrics(StrictModel):
    executions: int = Field(default=0, ge=0)
    successes: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def successes_cannot_exceed_executions(self) -> "ExecutionMetrics":
        if self.successes > self.executions:
            raise ValueError("successes cannot exceed executions")
        return self


class Capability(DomainObject):
    id: CapabilityId
    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    knowledge_ids: list[KnowledgeId] = Field(default_factory=list)
    experience_ids: list[ExperienceId] = Field(default_factory=list)
    sop_ids: list[SopId] = Field(default_factory=list)
    skill_ids: list[SkillId] = Field(default_factory=list)
    required_tool_ids: list[ToolId] = Field(default_factory=list)
    known_failures: list[str] = Field(default_factory=list)
    evaluator_ids: list[str] = Field(default_factory=list)
    regression_ids: list[str] = Field(default_factory=list)
    evidence: list[AnyObjectId] = Field(default_factory=list)
    maturity: CapabilityMaturity = CapabilityMaturity.L0
    metrics: ExecutionMetrics = Field(default_factory=ExecutionMetrics)
    last_verified: datetime | None = None
    status: CapabilityStatus = CapabilityStatus.CANDIDATE

    @model_validator(mode="after")
    def verified_requires_evidence(self) -> "Capability":
        if self.status is CapabilityStatus.VERIFIED:
            if not self.evidence:
                raise ValueError("verified Capability requires evidence")
            if self.last_verified is None:
                raise ValueError("verified Capability requires last_verified")
        return self
