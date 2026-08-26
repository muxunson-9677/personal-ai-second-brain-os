from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import Field, model_validator

from core.domain.common import DomainObject
from core.domain.ids import (
    AgentId,
    CapabilityId,
    ContextPackId,
    DecisionId,
    ExperienceId,
    ProjectId,
    TaskId,
)


class ProjectStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TaskStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    PARTIAL = "partial"
    FAILED = "failed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Task(DomainObject):
    id: TaskId
    request: str = Field(min_length=1)
    project_id: ProjectId | None = None
    task_type: str = Field(min_length=1)
    goal: str = Field(min_length=1)
    constraints: list[str] = Field(default_factory=list)
    risk_level: RiskLevel = RiskLevel.LOW
    required_capability_ids: list[CapabilityId] = Field(default_factory=list)
    context_pack_id: ContextPackId | None = None
    execution_plan: list[str] = Field(default_factory=list)
    executor_assignments: list[AgentId] = Field(default_factory=list)
    results: list[dict[str, Any]] = Field(default_factory=list)
    evaluation: dict[str, Any] = Field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    completed_at: datetime | None = None

    @model_validator(mode="after")
    def completed_task_requires_time(self) -> "Task":
        if self.status is TaskStatus.COMPLETED and self.completed_at is None:
            raise ValueError("completed Task requires completed_at")
        return self


class Project(DomainObject):
    id: ProjectId
    name: str = Field(min_length=1)
    goal: str = Field(min_length=1)
    current_state: str = Field(min_length=1)
    architecture: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    locked_items: list[str] = Field(default_factory=list)
    milestones: list[str] = Field(default_factory=list)
    active_task_ids: list[TaskId] = Field(default_factory=list)
    completed_task_ids: list[TaskId] = Field(default_factory=list)
    pending_task_ids: list[TaskId] = Field(default_factory=list)
    decision_ids: list[DecisionId] = Field(default_factory=list)
    experience_ids: list[ExperienceId] = Field(default_factory=list)
    capability_ids: list[CapabilityId] = Field(default_factory=list)
    important_files: list[str] = Field(default_factory=list)
    repositories: list[str] = Field(default_factory=list)
    recent_work: list[str] = Field(default_factory=list)
    last_session_summary: str = ""
    next_recommended_action: str = Field(min_length=1)
    status: ProjectStatus = ProjectStatus.ACTIVE
