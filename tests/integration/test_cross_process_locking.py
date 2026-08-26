import multiprocessing
from datetime import UTC, datetime, timedelta
from pathlib import Path

from adapters.index.projected_repository import ProjectedRepository
from adapters.index.sqlite import SQLiteProjection
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.layout import CanonicalLayout
from adapters.storage.repositories import ObjectAlreadyExistsError, YamlFileRepository
from core.domain.common import Provenance
from core.domain.project import Project, ProjectStatus


class _PausingProjection:
    def __init__(self, inner, entered, release) -> None:
        self.inner = inner
        self.entered = entered
        self.release = release

    def project(self, item) -> None:
        self.entered.set()
        if not self.release.wait(timeout=10):
            raise TimeoutError("projection release was not signalled")
        self.inner.project(item)


def _create_then_pause_projection(root: str, payload: dict, entered, release, results) -> None:
    brain = Path(root) / "brain"
    projection = SQLiteProjection(Path(root) / "data" / "brain.sqlite")
    repository = ProjectedRepository(
        YamlFileRepository(
            Project,
            CanonicalLayout(brain),
            JsonlAuditRepository(brain / "99_system" / "audit"),
        ),
        _PausingProjection(projection, entered, release),
    )
    try:
        repository.create(
            Project.model_validate(payload), actor="writer-a", reason="create v1"
        )
    except Exception as error:
        results.put(type(error).__name__)
    else:
        results.put("created")
    finally:
        projection.close()


def _update_while_first_projection_paused(
    root: str, payload: dict, attempted, finished, results
) -> None:
    brain = Path(root) / "brain"
    projection = SQLiteProjection(Path(root) / "data" / "brain.sqlite")
    repository = ProjectedRepository(
        YamlFileRepository(
            Project,
            CanonicalLayout(brain),
            JsonlAuditRepository(brain / "99_system" / "audit"),
        ),
        projection,
    )
    attempted.set()
    try:
        repository.update(
            Project.model_validate(payload), actor="writer-b", reason="update v2"
        )
    except Exception as error:
        results.put(type(error).__name__)
    else:
        results.put("updated")
    finally:
        finished.set()
        projection.close()


def _competing_create(root: str, payload: dict, start, results) -> None:
    brain = Path(root) / "brain"
    repository = YamlFileRepository(
        Project,
        CanonicalLayout(brain),
        JsonlAuditRepository(brain / "99_system" / "audit"),
    )
    start.wait()
    try:
        repository.create(
            Project.model_validate(payload), actor="worker", reason="lock race"
        )
    except ObjectAlreadyExistsError:
        results.put("already_exists")
    except Exception as error:
        results.put(type(error).__name__)
    else:
        results.put("created")


def test_canonical_create_is_serialized_across_processes(tmp_path: Path) -> None:
    now = datetime(2026, 8, 26, 12, 0, tzinfo=UTC)
    project = Project(
        id="prj_0123456789abcdef0123456789abcdef",
        name="Concurrent Project",
        goal="Write exactly once",
        current_state="new",
        next_recommended_action="continue",
        status=ProjectStatus.ACTIVE,
        created_at=now,
        updated_at=now,
        provenance=Provenance(actor="test", reason="race fixture"),
    )
    context = multiprocessing.get_context("spawn")
    start = context.Event()
    results = context.Queue()
    workers = [
        context.Process(
            target=_competing_create,
            args=(str(tmp_path), project.model_dump(mode="json"), start, results),
        )
        for _ in range(6)
    ]
    for worker in workers:
        worker.start()
    start.set()
    for worker in workers:
        worker.join(timeout=15)
        assert worker.exitcode == 0
    outcomes = sorted(results.get(timeout=2) for _ in workers)

    assert outcomes.count("created") == 1
    assert outcomes.count("already_exists") == 5
    assert (tmp_path / "brain" / "99_system" / "locks").is_dir()
    audit = JsonlAuditRepository(tmp_path / "brain" / "99_system" / "audit")
    assert len(audit.query(object_id=project.id)) == 1
    history = tmp_path / "brain" / "99_system" / "history" / project.id
    assert [path.name for path in history.glob("*.yaml")] == ["1.yaml"]


def test_projection_publication_cannot_reorder_across_processes(tmp_path: Path) -> None:
    now = datetime(2026, 8, 26, 12, 0, tzinfo=UTC)
    project = Project(
        id="prj_abcdef0123456789abcdef0123456789",
        name="Projection ordering",
        goal="Keep latest projection",
        current_state="v1",
        next_recommended_action="update",
        status=ProjectStatus.ACTIVE,
        created_at=now,
        updated_at=now,
        provenance=Provenance(actor="test", reason="ordering fixture"),
    )
    updated_data = project.model_dump(mode="python")
    updated_data.update(
        version=2,
        current_state="v2",
        updated_at=now + timedelta(seconds=1),
        provenance=Provenance(actor="test", reason="ordering update"),
    )
    updated = Project.model_validate(updated_data)
    initial_projection = SQLiteProjection(tmp_path / "data" / "brain.sqlite")
    initial_projection.close()
    context = multiprocessing.get_context("spawn")
    entered = context.Event()
    release = context.Event()
    attempted = context.Event()
    finished = context.Event()
    results = context.Queue()
    writer_a = context.Process(
        target=_create_then_pause_projection,
        args=(str(tmp_path), project.model_dump(mode="json"), entered, release, results),
    )
    writer_a.start()
    assert entered.wait(timeout=10)
    writer_b = context.Process(
        target=_update_while_first_projection_paused,
        args=(
            str(tmp_path),
            updated.model_dump(mode="json"),
            attempted,
            finished,
            results,
        ),
    )
    writer_b.start()
    assert attempted.wait(timeout=10)
    completed_before_release = finished.wait(timeout=1)
    release.set()
    writer_a.join(timeout=15)
    writer_b.join(timeout=15)

    assert writer_a.exitcode == 0
    assert writer_b.exitcode == 0
    assert completed_before_release is False
    assert sorted(results.get(timeout=2) for _ in range(2)) == ["created", "updated"]
    canonical = YamlFileRepository(
        Project,
        CanonicalLayout(tmp_path / "brain"),
        JsonlAuditRepository(tmp_path / "brain" / "99_system" / "audit"),
    )
    projection = SQLiteProjection(tmp_path / "data" / "brain.sqlite")
    assert canonical.get(project.id).version == 2
    assert projection.check_consistency(canonical.list()) == []
    projection.close()
