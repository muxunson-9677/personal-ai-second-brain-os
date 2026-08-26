from collections.abc import Callable
from datetime import datetime

from pydantic import Field

from core.domain.common import Provenance, StrictModel, utc_now
from core.domain.experience import Decision, DecisionStatus, Experience
from core.domain.ids import new_id
from core.domain.project import Project, ProjectStatus, Task, TaskStatus
from core.ports.repositories import (
    DecisionRepository,
    ExperienceRepository,
    ProjectRepository,
    TaskRepository,
)


class ProjectNotFoundError(LookupError):
    pass


class AmbiguousProjectError(LookupError):
    pass


class ProjectResume(StrictModel):
    project_id: str
    name: str
    goal: str
    current_state: str
    recent_work: list[str] = Field(default_factory=list)
    active_decisions: list[Decision] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    locked_items: list[str] = Field(default_factory=list)
    pending_tasks: list[Task] = Field(default_factory=list)
    recent_experiences: list[Experience] = Field(default_factory=list)
    last_session_summary: str = ""
    next_recommended_action: str


class ProjectService:
    def __init__(
        self,
        *,
        project_repository: ProjectRepository,
        task_repository: TaskRepository,
        decision_repository: DecisionRepository,
        experience_repository: ExperienceRepository,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.project_repository = project_repository
        self.task_repository = task_repository
        self.decision_repository = decision_repository
        self.experience_repository = experience_repository
        self.clock = clock

    def create(
        self,
        *,
        name: str,
        goal: str,
        current_state: str,
        constraints: list[str],
        locked_items: list[str],
        next_recommended_action: str,
        actor: str,
    ) -> Project:
        now = self.clock()
        project = Project(
            id=new_id("prj"),
            name=name,
            goal=goal,
            current_state=current_state,
            constraints=constraints,
            locked_items=locked_items,
            next_recommended_action=next_recommended_action,
            status=ProjectStatus.ACTIVE,
            created_at=now,
            updated_at=now,
            provenance=Provenance(actor=actor, reason=f"create Project: {name}"),
        )
        return self.project_repository.create(
            project, actor=actor, reason="create Project memory"
        )

    def update_memory(
        self,
        project_id: str,
        *,
        current_state: str,
        recent_work: list[str],
        decision_ids: list[str],
        pending_task_ids: list[str],
        experience_ids: list[str],
        last_session_summary: str,
        next_recommended_action: str,
        actor: str,
    ) -> Project:
        project = self.project_repository.get(project_id)
        data = project.model_dump(mode="python")
        data.update(
            {
                "version": project.version + 1,
                "updated_at": self.clock(),
                "current_state": current_state,
                "recent_work": recent_work,
                "decision_ids": decision_ids,
                "pending_task_ids": pending_task_ids,
                "experience_ids": experience_ids,
                "last_session_summary": last_session_summary,
                "next_recommended_action": next_recommended_action,
                "provenance": Provenance(
                    actor=actor,
                    source_ids=[*decision_ids, *pending_task_ids, *experience_ids],
                    reason="update Project resume memory",
                ),
            }
        )
        return self.project_repository.update(
            Project.model_validate(data),
            actor=actor,
            reason="update Project memory",
        )

    def status(self, project_id: str) -> ProjectStatus:
        return self.project_repository.get(project_id).status

    def resume(self, name_or_id: str) -> ProjectResume:
        project = self._resolve(name_or_id)
        decisions = [
            self.decision_repository.get(identifier)
            for identifier in project.decision_ids
        ]
        tasks = [
            self.task_repository.get(identifier)
            for identifier in project.pending_task_ids
        ]
        experiences = [
            self.experience_repository.get(identifier)
            for identifier in project.experience_ids
        ]
        return ProjectResume(
            project_id=project.id,
            name=project.name,
            goal=project.goal,
            current_state=project.current_state,
            recent_work=project.recent_work,
            active_decisions=[
                decision
                for decision in decisions
                if decision.status is DecisionStatus.ACTIVE
            ],
            constraints=project.constraints,
            locked_items=project.locked_items,
            pending_tasks=[
                task for task in tasks if task.status is TaskStatus.PENDING
            ],
            recent_experiences=experiences,
            last_session_summary=project.last_session_summary,
            next_recommended_action=project.next_recommended_action,
        )

    def _resolve(self, name_or_id: str) -> Project:
        if name_or_id.startswith("prj_"):
            try:
                return self.project_repository.get(name_or_id)
            except Exception as error:
                raise ProjectNotFoundError(name_or_id) from error
        matches = [
            project
            for project in self.project_repository.list()
            if project.name.casefold() == name_or_id.casefold()
        ]
        if not matches:
            raise ProjectNotFoundError(name_or_id)
        if len(matches) > 1:
            raise AmbiguousProjectError(name_or_id)
        return matches[0]
