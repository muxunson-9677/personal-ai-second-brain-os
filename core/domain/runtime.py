from enum import StrEnum
from typing import Any, Literal

from pydantic import Field, NonNegativeInt, PositiveInt

from core.domain.common import DomainObject, StrictModel
from core.domain.ids import (
    AgentId,
    AnyObjectId,
    CapabilityId,
    ContextPackId,
    DecisionId,
    ExperienceId,
    KnowledgeId,
    ProjectId,
    RuleId,
    SkillId,
    SourceId,
    TaskId,
    ToolId,
    JobId,
)


class ContextSelection(StrictModel):
    object_id: AnyObjectId
    object_version: PositiveInt
    score: float = Field(ge=0, le=100)
    reasons: list[str] = Field(min_length=1)


class ContextPack(DomainObject):
    id: ContextPackId
    task_id: TaskId
    project_id: ProjectId | None = None
    task_goal: str = ""
    task_request: str = ""
    project_current_state: str = ""
    constraints: list[str] = Field(default_factory=list)
    locked_items: list[str] = Field(default_factory=list)
    relevant_knowledge_ids: list[KnowledgeId] = Field(default_factory=list)
    relevant_experience_ids: list[ExperienceId] = Field(default_factory=list)
    relevant_error_ids: list[ExperienceId] = Field(default_factory=list)
    relevant_decision_ids: list[DecisionId] = Field(default_factory=list)
    capability_ids: list[CapabilityId] = Field(default_factory=list)
    skill_ids: list[SkillId] = Field(default_factory=list)
    relevant_rule_ids: list[RuleId] = Field(default_factory=list)
    regression_ids: list[str] = Field(default_factory=list)
    selections: list[ContextSelection] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    prohibited_actions: list[str] = Field(default_factory=list)
    policy_version: str = Field(min_length=1)
    size_budget: PositiveInt
    excluded_counts: dict[str, int] = Field(default_factory=dict)
    status: str = "compiled"


class ExecutionContextItem(StrictModel):
    object_id: AnyObjectId
    object_version: PositiveInt
    kind: str = Field(min_length=1)
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)
    reasons: list[str] = Field(min_length=1)


class ExecutionPackage(StrictModel):
    task_id: TaskId
    context_pack_id: ContextPackId
    project_id: ProjectId | None = None
    request: str = Field(min_length=1)
    goal: str = Field(min_length=1)
    task_type: str = Field(min_length=1)
    project_current_state: str = ""
    next_recommended_action: str = ""
    constraints: list[str] = Field(default_factory=list)
    locked_items: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    prohibited_actions: list[str] = Field(default_factory=list)
    context_items: list[ExecutionContextItem] = Field(default_factory=list)
    execution_plan: list[str] = Field(default_factory=list)
    result_contract: list[str] = Field(default_factory=list)
    status: Literal["ready_for_handoff"] = "ready_for_handoff"


class AvailabilityStatus(StrEnum):
    AVAILABLE = "available"
    NOT_CONFIGURED = "not_configured"
    NOT_AVAILABLE = "not_available"
    DISABLED = "disabled"


class AgentDefinition(DomainObject):
    id: AgentId
    name: str = Field(min_length=1)
    adapter: str = Field(min_length=1)
    supported_inputs: list[str] = Field(default_factory=list)
    supported_outputs: list[str] = Field(default_factory=list)
    required_tool_ids: list[ToolId] = Field(default_factory=list)
    status: AvailabilityStatus


class ToolDefinition(DomainObject):
    id: ToolId
    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    permissions: list[str] = Field(default_factory=list)
    has_side_effects: bool = False
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    status: AvailabilityStatus


class JobStage(StrEnum):
    CAPTURE = "capture"
    FINGERPRINT = "fingerprint"
    DEDUPLICATE = "deduplicate"
    MANIFEST = "manifest"
    PARSE = "parse"
    STRUCTURE = "structure"
    CANDIDATE = "candidate"
    CURATE = "curate"
    INDEX = "index"


class JobState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    PARTIAL = "partial"
    FAILED = "failed"
    COMPLETED = "completed"


class Job(DomainObject):
    id: JobId
    kind: str = Field(min_length=1)
    source_id: SourceId | None = None
    stage: JobStage
    state: JobState
    attempts: NonNegativeInt = 0
    retryable: bool = True
    last_error: str = ""
    output_ids: list[AnyObjectId] = Field(default_factory=list)
    status: str = "active"
