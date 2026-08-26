from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml

from core.domain.source import Source
from core.domain.reflection import ReflectionRecord
from core.ports.health import HealthProbeSnapshot
from adapters.storage.serialization import deserialize_model


class FileHealthProbe:
    _PATTERNS = (
        "01_raw/manifests/*.yaml",
        "02_knowledge/*.yaml",
        "03_experience/**/*.yaml",
        "04_decisions/*.yaml",
        "05_capabilities/rules/*.yaml",
        "05_capabilities/sops/*.yaml",
        "05_capabilities/skills/**/skill.yaml",
        "05_capabilities/registry/*.yaml",
        "06_projects/*/project.yaml",
        "06_projects/*/tasks/*.yaml",
        "08_context/*.yaml",
        "99_system/agents/*.yaml",
        "99_system/tools/*.yaml",
        "99_system/jobs/*.yaml",
    )

    def __init__(self, brain_root: Path) -> None:
        self.brain_root = brain_root.resolve()

    def scan(self) -> HealthProbeSnapshot:
        identifiers: list[str] = []
        source_less: list[str] = []
        malformed: list[str] = []
        for path in self._canonical_paths():
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("canonical YAML must be a mapping")
                identifier = data.get("id")
                if isinstance(identifier, str):
                    identifiers.append(identifier)
                if path.parent == self.brain_root / "02_knowledge" and not data.get("sources"):
                    source_less.append(identifier if isinstance(identifier, str) else path.stem)
            except (OSError, UnicodeError, yaml.YAMLError, ValueError):
                malformed.append(path.relative_to(self.brain_root).as_posix())
        counts = Counter(identifiers)
        staging_root = self.brain_root / "07_staging"
        staging_ids = [
            path.stem
            for path in [
                *staging_root.glob("*.yaml"),
                *(staging_root / "reflections").glob("*.yaml"),
            ]
        ]
        reflection_experience_ids: list[str] = []
        reflection_paths = [
            *(staging_root / "reflections").glob("*.yaml"),
            *(staging_root / "reflections" / "resolved").glob("*.yaml"),
        ]
        for path in reflection_paths:
            try:
                record = deserialize_model(
                    path.read_text(encoding="utf-8"), ReflectionRecord
                )
                reflection_experience_ids.append(record.experience_id)
            except (OSError, UnicodeError, yaml.YAMLError, ValueError):
                malformed.append(path.relative_to(self.brain_root).as_posix())
        history_versions: dict[str, list[int]] = {}
        invalid_history_paths: list[str] = []
        history_root = self.brain_root / "99_system" / "history"
        for directory in sorted(history_root.glob("*")):
            if not directory.is_dir():
                continue
            versions: list[int] = []
            for path in directory.glob("*.yaml"):
                try:
                    version = int(path.stem)
                except ValueError:
                    invalid_history_paths.append(
                        path.relative_to(self.brain_root).as_posix()
                    )
                    continue
                versions.append(version)
                if version < 1 or path.stem != str(version):
                    invalid_history_paths.append(
                        path.relative_to(self.brain_root).as_posix()
                    )
            history_versions[directory.name] = sorted(versions)
        return HealthProbeSnapshot(
            duplicate_ids=sorted(identifier for identifier, count in counts.items() if count > 1),
            knowledge_without_source_ids=sorted(source_less),
            staging_candidate_ids=sorted(staging_ids),
            reflection_experience_ids=sorted(reflection_experience_ids),
            history_versions=history_versions,
            invalid_history_paths=sorted(invalid_history_paths),
            malformed_paths=sorted(malformed),
        )

    def raw_digest(self, source: Source) -> str | None:
        path = (self.brain_root.parent / source.local_path).resolve()
        if not path.is_relative_to(self.brain_root) or not path.is_file():
            return None
        try:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            return digest.hexdigest()
        except OSError:
            return None

    def history_digest(self, object_id: str, version: int) -> str | None:
        path = self.brain_root / "99_system" / "history" / object_id / f"{version}.yaml"
        if not path.is_file():
            return None
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return None
            payload = json.dumps(
                data,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
        except (OSError, UnicodeError, TypeError, yaml.YAMLError):
            return None
        return hashlib.sha256(payload).hexdigest()

    def _canonical_paths(self) -> list[Path]:
        return sorted(
            {path for pattern in self._PATTERNS for path in self.brain_root.glob(pattern)}
        )
