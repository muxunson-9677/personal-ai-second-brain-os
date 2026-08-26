from __future__ import annotations

import json
import os
from pathlib import Path

from filelock import FileLock
from pydantic import TypeAdapter

from adapters.storage.atomic import atomic_write_text
from adapters.storage.locking import canonical_lock
from adapters.storage.serialization import deserialize_model, semantic_hash, serialize_model
from core.domain.ids import KnowledgeId
from core.domain.curation import CurationRecord
from core.domain.knowledge import Knowledge, KnowledgeStatus

_KNOWLEDGE_ID = TypeAdapter(KnowledgeId)


class FileStagingStore:
    def __init__(
        self, brain_root: Path, *, mutation_lock: FileLock | None = None
    ) -> None:
        self.directory = brain_root / "07_staging"
        self._lock = mutation_lock or canonical_lock(brain_root)

    def put(self, candidate: Knowledge) -> Path:
        with self._lock:
            return self._put_unlocked(candidate)

    def _put_unlocked(self, candidate: Knowledge) -> Path:
        if candidate.status is not KnowledgeStatus.CANDIDATE:
            raise ValueError("only candidate Knowledge can enter Staging")
        path = self.directory / f"{candidate.id}.yaml"
        if path.exists():
            existing = self.get(candidate.id)
            if semantic_hash(existing) != semantic_hash(candidate):
                raise FileExistsError(f"different staged candidate already exists: {candidate.id}")
            return path
        atomic_write_text(path, serialize_model(candidate))
        return path

    def get(self, candidate_id: str) -> Knowledge:
        _KNOWLEDGE_ID.validate_python(candidate_id)
        path = self.directory / f"{candidate_id}.yaml"
        if not path.exists():
            raise FileNotFoundError(f"staged candidate not found: {candidate_id}")
        return deserialize_model(path.read_text(encoding="utf-8"), Knowledge)

    def list(self) -> list[Knowledge]:
        if not self.directory.exists():
            return []
        return sorted(
            (
                deserialize_model(path.read_text(encoding="utf-8"), Knowledge)
                for path in self.directory.glob("*.yaml")
            ),
            key=lambda candidate: candidate.id,
        )

    def record_decision(self, record: CurationRecord, *, resolve: bool) -> None:
        with self._lock:
            self._record_decision_unlocked(record, resolve=resolve)

    def _record_decision_unlocked(
        self, record: CurationRecord, *, resolve: bool
    ) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        journal = self.directory / "decisions.jsonl"
        payload = json.dumps(
            record.model_dump(mode="json"),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        with journal.open("a", encoding="utf-8", newline="") as stream:
            stream.write(payload + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        if resolve:
            source = self.directory / f"{record.candidate_id}.yaml"
            if not source.exists():
                raise FileNotFoundError(
                    f"staged candidate not found: {record.candidate_id}"
                )
            destination = self.directory / "resolved" / source.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, destination)

    def decision_records(self) -> list[CurationRecord]:
        journal = self.directory / "decisions.jsonl"
        if not journal.exists():
            return []
        with journal.open("r", encoding="utf-8") as stream:
            return [CurationRecord.model_validate_json(line) for line in stream]
