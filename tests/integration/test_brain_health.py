from pathlib import Path
import json
import shutil

import yaml

from application.composition import build_application
from core.domain.common import Provenance
from core.domain.project import Project


def update_project_to_v2(app, project: Project) -> Project:
    data = project.model_dump(mode="python")
    data.update(
        version=2,
        current_state="updated",
        updated_at=project.updated_at,
        provenance=Provenance(actor="user", reason="health chain fixture"),
    )
    return app.repositories["project"].update(
        Project.model_validate(data), actor="user", reason="health chain fixture"
    )


def test_health_reports_all_required_failure_classes_and_survives_restart(
    tmp_path: Path,
) -> None:
    article = tmp_path / "canonical.md"
    article.write_text("# Canonical\n\nFiles are durable truth.\n", encoding="utf-8")
    pending = tmp_path / "pending.md"
    pending.write_text("# Pending\n\nAwait explicit curation.\n", encoding="utf-8")
    app = build_application(tmp_path)
    promoted = app.ingest(str(article), kind="file", promote=True)
    app.ingest(str(pending), kind="file", promote=False)
    knowledge_id = promoted["curation"][0]["knowledge_id"]
    source = app.repositories["source"].get(promoted["source_id"])

    raw_path = tmp_path / source.local_path
    raw_path.unlink()
    app.projection.remove(knowledge_id)

    capability = app.capability_service.register(
        actor="user",
        name="Broken linked capability",
        description="Fixture with an unresolved Tool link",
        required_tool_ids=["tool_0123456789abcdef0123456789abcdef"],
    )
    assert capability.required_tool_ids

    knowledge_path = tmp_path / "brain" / "02_knowledge" / "knw_ffffffffffffffffffffffffffffffff.yaml"
    data = yaml.safe_load(
        (tmp_path / "brain" / "02_knowledge" / f"{knowledge_id}.yaml").read_text(
            encoding="utf-8"
        )
    )
    data["id"] = "knw_ffffffffffffffffffffffffffffffff"
    data["sources"] = []
    knowledge_path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )

    project = app.create_project(
        name="Duplicate fixture",
        goal="Exercise health",
        current_state="M10",
        constraints=[],
        locked_items=[],
        next_recommended_action="Run health",
        actor="user",
    )
    original_project = (
        tmp_path / "brain" / "06_projects" / project.id / "project.yaml"
    )
    duplicate_project = (
        tmp_path
        / "brain"
        / "06_projects"
        / "prj_eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
        / "project.yaml"
    )
    duplicate_project.parent.mkdir(parents=True)
    shutil.copyfile(original_project, duplicate_project)

    report = app.health()
    kinds = {issue["kind"] for issue in report["issues"]}

    assert report["status"] == "degraded"
    assert {
        "broken_relation",
        "missing_raw",
        "knowledge_without_source",
        "staging_backlog",
        "duplicate_id",
        "index_inconsistency",
    } <= kinds
    assert report["counts"]["staging_candidates"] == 1

    app.projection.engine.dispose()
    restarted = build_application(tmp_path)
    restarted_kinds = {issue["kind"] for issue in restarted.health()["issues"]}
    assert "duplicate_id" in restarted_kinds
    assert "knowledge_without_source" in restarted_kinds


def test_clean_brain_health_is_derived_and_healthy(tmp_path: Path) -> None:
    report = build_application(tmp_path).health()

    assert report == {
        "status": "healthy",
        "issues": [],
        "counts": {
            "canonical_objects": 0,
            "staging_candidates": 0,
            "issues": 0,
        },
    }


def test_health_reports_audit_version_or_hash_divergence(tmp_path: Path) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Audit fixture",
        goal="Detect drift",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Check health",
        actor="user",
    )
    audit_path = next((tmp_path / "brain" / "99_system" / "audit").glob("*.jsonl"))
    event = json.loads(audit_path.read_text(encoding="utf-8"))
    event["after_hash"] = "0" * 64
    audit_path.write_text(json.dumps(event) + "\n", encoding="utf-8")

    report = app.health()

    assert any(
        issue["kind"] == "audit_inconsistency" and issue["object_id"] == project.id
        for issue in report["issues"]
    )


def test_health_detects_missing_current_history_and_tampered_raw(tmp_path: Path) -> None:
    article = tmp_path / "integrity.md"
    article.write_text("# Integrity\n\nRaw bytes must stay verifiable.\n", encoding="utf-8")
    app = build_application(tmp_path)
    ingested = app.ingest(str(article), kind="file", promote=True)
    project = app.create_project(
        name="Missing current",
        goal="Detect deletion",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Run health",
        actor="user",
    )
    source = app.repositories["source"].get(ingested["source_id"])
    (tmp_path / source.local_path).write_bytes(b"tampered raw bytes")
    (
        tmp_path
        / "brain"
        / "99_system"
        / "history"
        / source.id
        / "1.yaml"
    ).unlink()
    (
        tmp_path
        / "brain"
        / "06_projects"
        / project.id
        / "project.yaml"
    ).unlink()
    app.projection.remove(project.id)

    issues = app.health()["issues"]

    assert any(
        issue["kind"] == "missing_canonical" and issue["object_id"] == project.id
        for issue in issues
    )
    assert any(
        issue["kind"] == "history_inconsistency" and issue["object_id"] == source.id
        for issue in issues
    )
    assert any(
        issue["kind"] == "raw_hash_mismatch" and issue["object_id"] == source.id
        for issue in issues
    )


def test_health_starts_after_corrupt_projection_and_reports_recovery(
    tmp_path: Path,
) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Projection recovery",
        goal="Keep canonical memory available",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Rebuild projection",
        actor="user",
    )
    app.projection.close()
    database = tmp_path / "data" / "brain.sqlite"
    database.write_bytes(b"not a sqlite database")

    restarted = build_application(tmp_path)
    report = restarted.health()

    assert restarted.repositories["project"].get(project.id).id == project.id
    assert any(issue["kind"] == "projection_recovered" for issue in report["issues"])
    assert list((tmp_path / "data").glob("brain.sqlite.corrupt-*"))
    assert restarted.projection.check_consistency(
        [
            item
            for repository in restarted.repositories.values()
            for item in repository.list()
        ]
    ) == []


def test_health_survives_malformed_canonical_and_audit_files(tmp_path: Path) -> None:
    malformed = tmp_path / "brain" / "02_knowledge" / "broken.yaml"
    malformed.parent.mkdir(parents=True, exist_ok=True)
    malformed.write_text("[not: valid", encoding="utf-8")
    malformed_experience = (
        tmp_path / "brain" / "03_experience" / "success" / "broken.yaml"
    )
    malformed_experience.parent.mkdir(parents=True, exist_ok=True)
    malformed_experience.write_text("type: success\n", encoding="utf-8")
    audit = tmp_path / "brain" / "99_system" / "audit" / "broken.jsonl"
    audit.parent.mkdir(parents=True, exist_ok=True)
    audit.write_text("not-json\n", encoding="utf-8")

    app = build_application(tmp_path)
    report = app.health()
    kinds = {issue["kind"] for issue in report["issues"]}

    assert report["status"] == "degraded"
    assert "canonical_read_error" in kinds
    assert "audit_inconsistency" in kinds


def test_health_detects_paired_audit_and_history_version_loss(tmp_path: Path) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Complete chain",
        goal="Detect paired evidence loss",
        current_state="created",
        constraints=[],
        locked_items=[],
        next_recommended_action="Update once",
        actor="user",
    )
    update_project_to_v2(app, project)
    audit_path = next((tmp_path / "brain" / "99_system" / "audit").glob("*.jsonl"))
    events = [
        json.loads(line)
        for line in audit_path.read_text(encoding="utf-8").splitlines()
    ]
    audit_path.write_text(
        "\n".join(
            json.dumps(event)
            for event in events
            if not (event["object_id"] == project.id and event["after_version"] == 1)
        )
        + "\n",
        encoding="utf-8",
    )
    (
        tmp_path
        / "brain"
        / "99_system"
        / "history"
        / project.id
        / "1.yaml"
    ).unlink()

    issues = app.health()["issues"]

    assert any(
        issue["kind"] == "audit_inconsistency" and issue["object_id"] == project.id
        for issue in issues
    )
    assert any(
        issue["kind"] == "history_inconsistency" and issue["object_id"] == project.id
        for issue in issues
    )


def test_health_validates_audit_by_version_not_file_order(tmp_path: Path) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Reordered chain",
        goal="Treat JSONL order as non-authoritative",
        current_state="created",
        constraints=[],
        locked_items=[],
        next_recommended_action="Update once",
        actor="user",
    )
    update_project_to_v2(app, project)
    audit_path = next((tmp_path / "brain" / "99_system" / "audit").glob("*.jsonl"))
    lines = audit_path.read_text(encoding="utf-8").splitlines()
    audit_path.write_text("\n".join(reversed(lines)) + "\n", encoding="utf-8")

    assert app.health()["status"] == "healthy"


def test_health_detects_broken_audit_before_hash_chain(tmp_path: Path) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Hash chain",
        goal="Detect a severed predecessor link",
        current_state="created",
        constraints=[],
        locked_items=[],
        next_recommended_action="Update once",
        actor="user",
    )
    update_project_to_v2(app, project)
    audit_path = next((tmp_path / "brain" / "99_system" / "audit").glob("*.jsonl"))
    events = [
        json.loads(line)
        for line in audit_path.read_text(encoding="utf-8").splitlines()
    ]
    for event in events:
        if event["object_id"] == project.id and event["after_version"] == 2:
            event["before_hash"] = "0" * 64
    audit_path.write_text(
        "\n".join(json.dumps(event) for event in events) + "\n",
        encoding="utf-8",
    )

    assert any(
        issue["kind"] == "audit_inconsistency"
        and issue["object_id"] == project.id
        and "hash chain" in issue["detail"]
        for issue in app.health()["issues"]
    )


def test_health_rejects_create_action_after_version_one(tmp_path: Path) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Action chain",
        goal="Keep create limited to version one",
        current_state="created",
        constraints=[],
        locked_items=[],
        next_recommended_action="Update once",
        actor="user",
    )
    update_project_to_v2(app, project)
    audit_path = next((tmp_path / "brain" / "99_system" / "audit").glob("*.jsonl"))
    events = [
        json.loads(line)
        for line in audit_path.read_text(encoding="utf-8").splitlines()
    ]
    for event in events:
        if event["object_id"] == project.id and event["after_version"] == 2:
            event["action"] = "create"
    audit_path.write_text(
        "\n".join(json.dumps(event) for event in events) + "\n",
        encoding="utf-8",
    )

    assert any(
        issue["kind"] == "audit_inconsistency"
        and issue["object_id"] == project.id
        and "hash chain" in issue["detail"]
        for issue in app.health()["issues"]
    )


def test_health_rejects_successful_audit_without_after_metadata(
    tmp_path: Path,
) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Incomplete Audit",
        goal="Require successful transition metadata",
        current_state="created",
        constraints=[],
        locked_items=[],
        next_recommended_action="Check Audit",
        actor="user",
    )
    audit_path = next((tmp_path / "brain" / "99_system" / "audit").glob("*.jsonl"))
    event = json.loads(audit_path.read_text(encoding="utf-8"))
    event.update(
        id="audit_ffffffffffffffffffffffffffffffff",
        after_version=None,
        after_hash=None,
    )
    with audit_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event) + "\n")

    assert any(
        issue["kind"] == "audit_inconsistency"
        and issue["object_id"] == project.id
        and "lacks after_version" in issue["detail"]
        for issue in app.health()["issues"]
    )


def test_health_rejects_noncanonical_duplicate_history_name(tmp_path: Path) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Canonical history names",
        goal="Do not collapse alias paths",
        current_state="created",
        constraints=[],
        locked_items=[],
        next_recommended_action="Check History",
        actor="user",
    )
    history = tmp_path / "brain" / "99_system" / "history" / project.id
    shutil.copyfile(history / "1.yaml", history / "01.yaml")

    assert any(
        issue["kind"] == "history_inconsistency"
        and (
            issue["object_id"] == project.id
            or issue["path"].endswith(f"{project.id}/01.yaml")
        )
        for issue in app.health()["issues"]
    )


def test_health_streams_raw_hashing_without_path_read_bytes(
    tmp_path: Path, monkeypatch
) -> None:
    article = tmp_path / "streamed.md"
    article.write_text("# Streamed\n\nHash Raw in bounded chunks.\n", encoding="utf-8")
    app = build_application(tmp_path)
    app.ingest(str(article), kind="file", promote=True)

    def reject_read_bytes(_path: Path) -> bytes:
        raise AssertionError("Raw integrity must not load the whole file")

    monkeypatch.setattr(Path, "read_bytes", reject_read_bytes)

    assert app.health()["status"] == "healthy"
