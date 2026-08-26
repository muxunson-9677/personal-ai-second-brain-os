import hashlib
import re
from pathlib import Path

from filelock import FileLock

from adapters.storage.atomic import atomic_write_bytes
from adapters.storage.locking import canonical_lock
from core.ports.ingestion import RawArtifact

_SAFE_CATEGORY = re.compile(r"^[a-z0-9_-]+$")


class FileRawStore:
    def __init__(
        self, brain_root: Path, *, mutation_lock: FileLock | None = None
    ) -> None:
        self.brain_root = brain_root
        self._lock = mutation_lock or canonical_lock(brain_root)

    def capture(
        self, content: bytes, *, original_name: str, category: str
    ) -> RawArtifact:
        with self._lock:
            return self._capture_unlocked(
                content, original_name=original_name, category=category
            )

    def _capture_unlocked(
        self, content: bytes, *, original_name: str, category: str
    ) -> RawArtifact:
        if not _SAFE_CATEGORY.fullmatch(category):
            raise ValueError("Raw category must be a safe lowercase path segment")
        safe_name = Path(original_name.replace("\\", "/")).name or "source.bin"
        fingerprint = hashlib.sha256(content).hexdigest()
        fingerprint_directory = self.brain_root / "01_raw" / category / fingerprint
        existing = sorted(
            path
            for path in (self.brain_root / "01_raw").glob(f"*/{fingerprint}/*")
            if path.is_file()
        )
        if existing:
            path = existing[0]
            if path.read_bytes() != content:
                raise RuntimeError("SHA-256 collision or corrupted Raw artifact")
            return self._artifact(path, fingerprint, len(content), deduplicated=True)
        path = fingerprint_directory / safe_name
        atomic_write_bytes(path, content)
        return self._artifact(path, fingerprint, len(content), deduplicated=False)

    def read(self, local_path: str) -> bytes:
        path = (self.brain_root.parent / local_path).resolve()
        brain = self.brain_root.resolve()
        if not path.is_relative_to(brain):
            raise ValueError("Raw path escapes brain root")
        return path.read_bytes()

    def _artifact(
        self, path: Path, fingerprint: str, size: int, *, deduplicated: bool
    ) -> RawArtifact:
        relative = path.relative_to(self.brain_root.parent)
        return RawArtifact(
            content_hash=fingerprint,
            local_path=str(relative),
            size=size,
            deduplicated=deduplicated,
        )
