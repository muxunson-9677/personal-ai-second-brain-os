import shutil
from pathlib import Path
from uuid import uuid4

from sqlalchemy.exc import DatabaseError

from adapters.index.sqlite import SQLiteProjection


def _quarantine(database_path: Path) -> list[Path]:
    token = uuid4().hex
    quarantined: list[Path] = []
    for path in (
        database_path,
        Path(f"{database_path}-wal"),
        Path(f"{database_path}-shm"),
    ):
        if not path.exists():
            continue
        target = path.with_name(f"{path.name}.corrupt-{token}")
        try:
            path.replace(target)
        except PermissionError:
            shutil.copy2(path, target)
            try:
                path.unlink()
            except PermissionError:
                path.write_bytes(b"")
        quarantined.append(target)
    return quarantined


def open_recovering_projection(
    database_path: Path,
) -> tuple[SQLiteProjection, list[Path]]:
    if database_path.is_file() and database_path.stat().st_size >= 16:
        with database_path.open("rb") as stream:
            if stream.read(16) != b"SQLite format 3\x00":
                quarantined = _quarantine(database_path)
                return SQLiteProjection(database_path), quarantined
    try:
        return SQLiteProjection(database_path), []
    except DatabaseError:
        quarantined = _quarantine(database_path)
        return SQLiteProjection(database_path), quarantined


def recover_projection(
    projection: SQLiteProjection, database_path: Path
) -> tuple[SQLiteProjection, list[Path]]:
    projection.close()
    quarantined = _quarantine(database_path)
    return SQLiteProjection(database_path), quarantined
