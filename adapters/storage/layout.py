from collections.abc import Iterable
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from core.domain.capability import Capability, PreventionRule, Skill, SOP
from core.domain.experience import Decision, Experience, ExperienceType
from core.domain.ids import AnyObjectId
from core.domain.knowledge import Knowledge
from core.domain.project import Project, Task
from core.domain.runtime import AgentDefinition, ContextPack, Job, ToolDefinition
from core.domain.source import Source

_ID_ADAPTER = TypeAdapter(AnyObjectId)

_EXPERIENCE_FOLDERS = {
    ExperienceType.SUCCESS: "successes",
    ExperienceType.FAILURE: "failures",
    ExperienceType.ERROR: "errors",
    ExperienceType.INCIDENT: "incidents",
    ExperienceType.EXPERIMENT: "experiments",
    ExperienceType.FEEDBACK: "feedback",
    ExperienceType.LESSON: "lessons",
    ExperienceType.POSTMORTEM: "postmortems",
    ExperienceType.OBSERVATION: "observations",
    ExperienceType.PREFERENCE: "preferences",
    ExperienceType.CONSTRAINT: "constraints",
}


def _safe_segment(value: str) -> str:
    if not value or value in {".", ".."} or any(
        character in value for character in ("/", "\\", ":")
    ):
        raise ValueError(f"unsafe path segment: {value!r}")
    return value


class CanonicalLayout:
    def __init__(self, brain_root: Path) -> None:
        self.brain_root = brain_root

    def canonical_path(self, item: Any) -> Path:
        object_id = _safe_segment(item.id)
        if isinstance(item, Source):
            return self.brain_root / "01_raw" / "manifests" / f"{object_id}.yaml"
        if isinstance(item, Knowledge):
            return self.brain_root / "02_knowledge" / f"{object_id}.yaml"
        if isinstance(item, Experience):
            folder = _EXPERIENCE_FOLDERS[item.type]
            return self.brain_root / "03_experience" / folder / f"{object_id}.yaml"
        if isinstance(item, Decision):
            return self.brain_root / "04_decisions" / f"{object_id}.yaml"
        if isinstance(item, PreventionRule):
            return self.brain_root / "05_capabilities" / "rules" / f"{object_id}.yaml"
        if isinstance(item, SOP):
            return self.brain_root / "05_capabilities" / "sops" / f"{object_id}.yaml"
        if isinstance(item, Skill):
            return (
                self.brain_root
                / "05_capabilities"
                / "skills"
                / _safe_segment(item.name)
                / "skill.yaml"
            )
        if isinstance(item, Capability):
            return (
                self.brain_root
                / "05_capabilities"
                / "registry"
                / f"{object_id}.yaml"
            )
        if isinstance(item, Project):
            return self.brain_root / "06_projects" / object_id / "project.yaml"
        if isinstance(item, Task):
            project = item.project_id or "_unassigned"
            return (
                self.brain_root
                / "06_projects"
                / _safe_segment(project)
                / "tasks"
                / f"{object_id}.yaml"
            )
        if isinstance(item, ContextPack):
            return self.brain_root / "08_context" / f"{object_id}.yaml"
        if isinstance(item, AgentDefinition):
            return self.brain_root / "99_system" / "agents" / f"{object_id}.yaml"
        if isinstance(item, ToolDefinition):
            return self.brain_root / "99_system" / "tools" / f"{object_id}.yaml"
        if isinstance(item, Job):
            return self.brain_root / "99_system" / "jobs" / f"{object_id}.yaml"
        raise TypeError(f"No canonical path for {type(item).__name__}")

    def history_path(self, object_id: str, version: int) -> Path:
        _ID_ADAPTER.validate_python(object_id)
        if version < 1:
            raise ValueError("history version must be positive")
        return (
            self.brain_root
            / "99_system"
            / "history"
            / _safe_segment(object_id)
            / f"{version}.yaml"
        )

    def candidate_paths(self, model_type: type[Any]) -> Iterable[Path]:
        patterns: dict[type[Any], str] = {
            Source: "01_raw/manifests/*.yaml",
            Knowledge: "02_knowledge/*.yaml",
            Experience: "03_experience/**/*.yaml",
            Decision: "04_decisions/*.yaml",
            PreventionRule: "05_capabilities/rules/*.yaml",
            SOP: "05_capabilities/sops/*.yaml",
            Skill: "05_capabilities/skills/**/skill.yaml",
            Capability: "05_capabilities/registry/*.yaml",
            Project: "06_projects/*/project.yaml",
            Task: "06_projects/*/tasks/*.yaml",
            ContextPack: "08_context/*.yaml",
            AgentDefinition: "99_system/agents/*.yaml",
            ToolDefinition: "99_system/tools/*.yaml",
            Job: "99_system/jobs/*.yaml",
        }
        try:
            pattern = patterns[model_type]
        except KeyError as error:
            raise TypeError(f"No canonical collection for {model_type.__name__}") from error
        return self.brain_root.glob(pattern)
