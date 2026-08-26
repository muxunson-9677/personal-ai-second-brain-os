from pathlib import Path

from filelock import FileLock


def canonical_lock(brain_root: Path, *, timeout: float = 30) -> FileLock:
    directory = brain_root / "99_system" / "locks"
    directory.mkdir(parents=True, exist_ok=True)
    return FileLock(directory / "canonical.lock", timeout=timeout)
