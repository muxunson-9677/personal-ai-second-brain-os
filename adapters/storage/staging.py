from pathlib import Path

from pydantic import TypeAdapter

from adapters.storage.atomic import atomic_write_text
from adapters.storage.serialization import deserialize_model, semantic_hash, serialize_model
from core.domain.ids import KnowledgeId
from core.domain.knowledge import Knowledge, KnowledgeStatus

_KNOWLEDGE_ID = TypeAdapter(KnowledgeId)


class FileStagingStore:
    def __init__(self, brain_root: Path) -> None:
        self.directory = brain_root / "07_staging"

    def put(self, candidate: Knowledge) -> Path:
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
