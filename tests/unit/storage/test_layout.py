from datetime import datetime
from pathlib import Path

import pytest

from adapters.storage.layout import CanonicalLayout
from core.domain.common import Provenance
from core.domain.experience import Experience, ExperienceType, Impact
from core.domain.project import RiskLevel, Task, TaskStatus
from core.domain.source import Source, SourceStatus, SourceType


def common(fixed_time: datetime) -> dict[str, object]:
    return {
        "created_at": fixed_time,
        "updated_at": fixed_time,
        "provenance": Provenance(actor="user", reason="test"),
    }


def test_layout_maps_objects_to_canonical_collections(
    tmp_path: Path, fixed_time: datetime
) -> None:
    layout = CanonicalLayout(tmp_path / "brain")
    source = Source(
        id="src_0123456789abcdef0123456789abcdef",
        type=SourceType.ARTICLE,
        title="Article",
        local_path="brain/01_raw/articles/hash/article.md",
        ingested_at=fixed_time,
        content_hash="a" * 64,
        mime_type="text/markdown",
        status=SourceStatus.ACTIVE,
        **common(fixed_time),
    )
    experience = Experience(
        id="exp_0123456789abcdef0123456789abcdef",
        type=ExperienceType.ERROR,
        title="Error",
        context="A task",
        expected="Scoped change",
        actual="Out-of-scope change",
        impact=Impact.MEDIUM,
        status="active",
        **common(fixed_time),
    )

    assert layout.canonical_path(source) == (
        tmp_path
        / "brain"
        / "01_raw"
        / "manifests"
        / f"{source.id}.yaml"
    )
    assert layout.canonical_path(experience).parent.name == "errors"


def test_layout_nests_project_tasks_and_versions_history(
    tmp_path: Path, fixed_time: datetime
) -> None:
    layout = CanonicalLayout(tmp_path / "brain")
    task = Task(
        id="task_0123456789abcdef0123456789abcdef",
        request="Continue project",
        project_id="prj_0123456789abcdef0123456789abcdef",
        task_type="project_resume",
        goal="Resume",
        risk_level=RiskLevel.LOW,
        status=TaskStatus.PENDING,
        **common(fixed_time),
    )

    assert layout.canonical_path(task) == (
        tmp_path
        / "brain"
        / "06_projects"
        / task.project_id
        / "tasks"
        / f"{task.id}.yaml"
    )
    assert layout.history_path(task.id, 3) == (
        tmp_path / "brain" / "99_system" / "history" / task.id / "3.yaml"
    )


def test_layout_rejects_unsafe_history_identity(tmp_path: Path) -> None:
    layout = CanonicalLayout(tmp_path / "brain")

    with pytest.raises(ValueError):
        layout.history_path("../../escape", 1)

    with pytest.raises(ValueError):
        layout.history_path("src_0123456789abcdef0123456789abcdef", 0)
