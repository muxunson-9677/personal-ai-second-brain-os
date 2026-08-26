from datetime import datetime
from pathlib import Path

import pytest

from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.layout import CanonicalLayout
from adapters.storage.repositories import YamlFileRepository
from core.domain.common import Provenance
from core.domain.experience import Decision, DecisionStatus, Experience, ExperienceType
from core.domain.project import Project, ProjectStatus, RiskLevel, Task, TaskStatus
from core.services.projects import AmbiguousProjectError, ProjectNotFoundError, ProjectService


def repositories(brain: Path, fixed_time: datetime):
    audit = JsonlAuditRepository(brain / "99_system" / "audit")
    layout = CanonicalLayout(brain)
    return {
        "project": YamlFileRepository(Project, layout, audit, clock=lambda: fixed_time),
        "task": YamlFileRepository(Task, layout, audit, clock=lambda: fixed_time),
        "decision": YamlFileRepository(Decision, layout, audit, clock=lambda: fixed_time),
        "experience": YamlFileRepository(Experience, layout, audit, clock=lambda: fixed_time),
        "audit": audit,
    }


def test_project_resume_reconstructs_complete_context_after_cold_restart(
    tmp_path: Path, fixed_time: datetime
) -> None:
    brain = tmp_path / "brain"
    repos = repositories(brain, fixed_time)
    service = ProjectService(
        project_repository=repos["project"],
        task_repository=repos["task"],
        decision_repository=repos["decision"],
        experience_repository=repos["experience"],
        clock=lambda: fixed_time,
    )
    project = service.create(
        name="Second Brain",
        goal="Reach V1",
        current_state="M7",
        constraints=["Files are canonical"],
        locked_items=["CONSTITUTION.md"],
        next_recommended_action="Implement Context Compiler",
        actor="user",
    )
    common = {
        "created_at": fixed_time,
        "updated_at": fixed_time,
        "provenance": Provenance(actor="user", reason="fixture"),
    }
    active = Decision(
        id="dec_0123456789abcdef0123456789abcdef",
        project_id=project.id,
        question="Storage truth?",
        decision="Files",
        reasons=["Constitution"],
        status=DecisionStatus.ACTIVE,
        **common,
    )
    old = Decision(
        id="dec_abcdef0123456789abcdef0123456789",
        project_id=project.id,
        question="Old choice?",
        decision="Old",
        reasons=["Historical"],
        status=DecisionStatus.SUPERSEDED,
        superseded_by=active.id,
        **common,
    )
    pending = Task(
        id="task_0123456789abcdef0123456789abcdef",
        request="Build Context Compiler",
        project_id=project.id,
        task_type="runtime",
        goal="Compile relevant context",
        risk_level=RiskLevel.MEDIUM,
        status=TaskStatus.PENDING,
        **common,
    )
    experience = Experience(
        id="exp_0123456789abcdef0123456789abcdef",
        type=ExperienceType.LESSON,
        title="Do not dump the whole Brain",
        project_id=project.id,
        context="Context design",
        actual="Bounded selection is required",
        lessons=["Use relevance budgets"],
        status="active",
        **common,
    )
    repos["decision"].create(active, actor="user", reason="fixture")
    repos["decision"].create(old, actor="user", reason="fixture")
    repos["task"].create(pending, actor="user", reason="fixture")
    repos["experience"].create(experience, actor="user", reason="fixture")
    service.update_memory(
        project.id,
        current_state="M7 complete",
        recent_work=["Implemented canonical Project memory"],
        decision_ids=[active.id, old.id],
        pending_task_ids=[pending.id],
        experience_ids=[experience.id],
        last_session_summary="Project memory is durable",
        next_recommended_action="Implement Context Compiler",
        actor="user",
    )

    restarted_repos = repositories(brain, fixed_time)
    restarted = ProjectService(
        project_repository=restarted_repos["project"],
        task_repository=restarted_repos["task"],
        decision_repository=restarted_repos["decision"],
        experience_repository=restarted_repos["experience"],
        clock=lambda: fixed_time,
    )
    resume = restarted.resume("second brain")

    assert resume.goal == "Reach V1"
    assert resume.current_state == "M7 complete"
    assert resume.recent_work == ["Implemented canonical Project memory"]
    assert [decision.id for decision in resume.active_decisions] == [active.id]
    assert resume.constraints == ["Files are canonical"]
    assert resume.locked_items == ["CONSTITUTION.md"]
    assert [task.id for task in resume.pending_tasks] == [pending.id]
    assert [item.id for item in resume.recent_experiences] == [experience.id]
    assert resume.next_recommended_action == "Implement Context Compiler"
    assert restarted.resume(project.id) == resume
    assert restarted.status(project.id) is ProjectStatus.ACTIVE
    assert [item.version for item in restarted_repos["project"].history(project.id)] == [1, 2]


def test_project_resolution_reports_missing_and_ambiguous_names(
    tmp_path: Path, fixed_time: datetime
) -> None:
    repos = repositories(tmp_path / "brain", fixed_time)
    service = ProjectService(
        project_repository=repos["project"],
        task_repository=repos["task"],
        decision_repository=repos["decision"],
        experience_repository=repos["experience"],
        clock=lambda: fixed_time,
    )
    with pytest.raises(ProjectNotFoundError):
        service.resume("missing")
    for name in ("Alpha", "alpha"):
        service.create(
            name=name,
            goal="Goal",
            current_state="New",
            constraints=[],
            locked_items=[],
            next_recommended_action="Start",
            actor="user",
        )
    with pytest.raises(AmbiguousProjectError):
        service.resume("ALPHA")
