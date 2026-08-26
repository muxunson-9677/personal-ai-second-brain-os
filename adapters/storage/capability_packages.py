from pathlib import Path

from adapters.storage.atomic import atomic_write_text
from core.domain.capability import Skill


class FileSkillPackageStore:
    def __init__(self, brain_root: Path) -> None:
        self.brain_root = brain_root

    def package_path(self, skill: Skill) -> Path:
        path = (self.brain_root.parent / skill.package_path).resolve()
        if not path.is_relative_to(self.brain_root.resolve()):
            raise ValueError("Skill package escapes brain root")
        return path

    def initialize(self, skill: Skill, skill_markdown: str) -> Path:
        path = self.package_path(skill)
        for folder in ("examples", "scripts", "tests", "resources", "evals"):
            (path / folder).mkdir(parents=True, exist_ok=True)
        atomic_write_text(path / "SKILL.md", skill_markdown)
        return path

    def test_paths_exist(self, skill: Skill, test_paths: list[str]) -> bool:
        package = self.package_path(skill)
        return bool(test_paths) and all(
            (package / relative).resolve().is_relative_to(package)
            and (package / relative).is_file()
            for relative in test_paths
        )
