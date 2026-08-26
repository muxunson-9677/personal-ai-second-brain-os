from __future__ import annotations

from typing import Generic, Protocol, TypeVar, runtime_checkable

from core.domain.audit import AuditAction, AuditEvent
from core.domain.capability import Capability, PreventionRule, Skill, SOP
from core.domain.experience import Decision, Experience
from core.domain.knowledge import Knowledge
from core.domain.project import Project, Task
from core.domain.runtime import ContextPack, Job
from core.domain.runtime import ToolDefinition
from core.domain.source import Source

T = TypeVar("T")


@runtime_checkable
class Repository(Protocol, Generic[T]):
    def create(
        self,
        item: T,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> T: ...

    def get(self, object_id: str) -> T: ...

    def list(self) -> list[T]: ...

    def update(
        self,
        item: T,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> T: ...

    def history(self, object_id: str) -> list[T]: ...

    def restore(
        self,
        object_id: str,
        version: int,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> T: ...


class SourceRepository(Repository[Source], Protocol):
    pass


class KnowledgeRepository(Repository[Knowledge], Protocol):
    pass


class ExperienceRepository(Repository[Experience], Protocol):
    pass


class DecisionRepository(Repository[Decision], Protocol):
    pass


class RuleRepository(Repository[PreventionRule], Protocol):
    pass


class SOPRepository(Repository[SOP], Protocol):
    pass


class SkillRepository(Repository[Skill], Protocol):
    pass


class CapabilityRepository(Repository[Capability], Protocol):
    pass


class ProjectRepository(Repository[Project], Protocol):
    pass


class TaskRepository(Repository[Task], Protocol):
    pass


class ContextPackRepository(Repository[ContextPack], Protocol):
    pass


class JobRepository(Repository[Job], Protocol):
    pass


class ToolRepository(Repository[ToolDefinition], Protocol):
    pass


class AuditRepository(Protocol):
    def append(self, event: AuditEvent) -> None: ...

    def query(
        self,
        *,
        object_id: str | None = None,
        correlation_id: str | None = None,
        action: AuditAction | None = None,
    ) -> list[AuditEvent]: ...
