from pathlib import Path
from typing import Protocol

from core.domain.capability import Skill


class SkillPackageStore(Protocol):
    def initialize(self, skill: Skill, skill_markdown: str) -> Path: ...

    def package_path(self, skill: Skill) -> Path: ...

    def test_paths_exist(self, skill: Skill, test_paths: list[str]) -> bool: ...
