from __future__ import annotations

from pathlib import Path

from filelock import FileLock
import yaml

from adapters.storage.atomic import atomic_write_text
from adapters.storage.locking import canonical_lock
from adapters.storage.serialization import deserialize_model, serialize_model
from core.domain.reflection import ReflectionRecord, ReflectionStatus


class FileReflectionStore:
    def __init__(
        self, brain_root: Path, *, mutation_lock: FileLock | None = None
    ) -> None:
        self.directory = brain_root / "07_staging" / "reflections"
        self.resolved_directory = self.directory / "resolved"
        self._lock = mutation_lock or canonical_lock(brain_root)

    def put(self, record: ReflectionRecord) -> None:
        directory = (
            self.resolved_directory
            if record.status is ReflectionStatus.RESOLVED
            else self.directory
        )
        path = directory / f"{record.id}.yaml"
        with self._lock:
            if path.exists():
                raise FileExistsError(f"reflection already exists: {record.id}")
            atomic_write_text(path, serialize_model(record))

    def list(self) -> list[ReflectionRecord]:
        if not self.directory.exists():
            return []
        return self._read_valid(sorted(self.directory.glob("*.yaml")))

    def list_all(self) -> list[ReflectionRecord]:
        paths = [
            *self.directory.glob("*.yaml"),
            *self.resolved_directory.glob("*.yaml"),
        ]
        return self._read_valid(sorted(paths))

    def get(self, record_id: str) -> ReflectionRecord:
        for directory in (self.directory, self.resolved_directory):
            path = directory / f"{record_id}.yaml"
            if path.is_file():
                return deserialize_model(path.read_text(encoding="utf-8"), ReflectionRecord)
        raise FileNotFoundError(f"reflection not found: {record_id}")

    def save(self, record: ReflectionRecord) -> None:
        directory = (
            self.resolved_directory
            if record.status is ReflectionStatus.RESOLVED
            else self.directory
        )
        path = directory / f"{record.id}.yaml"
        with self._lock:
            if not path.is_file():
                raise FileNotFoundError(f"reflection not found: {record.id}")
            atomic_write_text(path, serialize_model(record))

    def resolve(self, record: ReflectionRecord) -> None:
        if record.status is not ReflectionStatus.RESOLVED:
            raise ValueError("resolved reflection record required")
        pending = self.directory / f"{record.id}.yaml"
        resolved = self.resolved_directory / f"{record.id}.yaml"
        with self._lock:
            if not pending.is_file():
                raise FileNotFoundError(f"pending reflection not found: {record.id}")
            atomic_write_text(resolved, serialize_model(record))
            try:
                pending.unlink()
            except Exception:
                if resolved.exists():
                    resolved.unlink()
                raise

    @staticmethod
    def _read_valid(paths: list[Path]) -> list[ReflectionRecord]:
        records: list[ReflectionRecord] = []
        for path in paths:
            try:
                records.append(
                    deserialize_model(path.read_text(encoding="utf-8"), ReflectionRecord)
                )
            except (OSError, UnicodeError, ValueError, yaml.YAMLError):
                continue
        return records
