from datetime import timedelta
from pathlib import Path

import pytest

from application.composition import build_application
from core.domain.common import Provenance
from core.domain.curation import CuratorDecision
from core.domain.project import Task, TaskStatus


def create_verified_feedback(app):
    project = app.create_project(
        name="Recovery Project",
        goal="Recover a partially applied reflection",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Reflect",
        actor="user",
    )
    capability = app.capability_service.register(
        actor="user",
        name="Recoverable capability",
        description="Carries durable evidence and SOP links",
    )
    created = app.create_task(
        request="Complete recoverable work",
        project_id=project.id,
        task_type="recovery_fixture",
        goal="Prove restart recovery",
        constraints=[],
        risk_level="low",
        acceptance_criteria=["Evidence is durable"],
        permissions=[],
        prohibited_actions=[],
        required_capability_ids=[capability.id],
    )
    task = app.repositories["task"].get(created["task"]["id"])
    completed_at = task.updated_at + timedelta(seconds=1)
    data = task.model_dump(mode="python")
    data.update(
        version=task.version + 1,
        updated_at=completed_at,
        status=TaskStatus.COMPLETED,
        completed_at=completed_at,
        evaluation={"passed": True, "evidence": ["pytest:passed"]},
        provenance=Provenance(
            actor="evaluator", source_ids=[task.id], reason="recovery fixture passed"
        ),
    )
    app.repositories["task"].update(
        Task.model_validate(data), actor="evaluator", reason="complete recovery fixture"
    )
    return project, capability, task


def test_verified_success_stages_sop_candidate_without_inflating_capability(
    tmp_path: Path,
) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Reflection Project",
        goal="Learn from real success",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Reflect",
        actor="user",
    )
    capability = app.capability_service.register(
        actor="user",
        name="Scoped UI editing",
        description="Edit one approved page without scope drift",
    )
    created = app.create_task(
        request="Make a scoped edit",
        project_id=project.id,
        task_type="ui_page_edit",
        goal="Change one page",
        constraints=[],
        risk_level="low",
        acceptance_criteria=["Tests pass"],
        permissions=["Edit Page.tsx"],
        prohibited_actions=[],
        required_capability_ids=[capability.id],
    )
    task = app.repositories["task"].get(created["task"]["id"])
    completed_at = task.updated_at + timedelta(seconds=1)
    data = task.model_dump(mode="python")
    data.update(
        version=task.version + 1,
        updated_at=completed_at,
        status=TaskStatus.COMPLETED,
        completed_at=completed_at,
        evaluation={"passed": True, "evidence": ["pytest:passed"]},
        provenance=Provenance(
            actor="evaluator", source_ids=[task.id], reason="real evaluation passed"
        ),
    )
    app.repositories["task"].update(
        Task.model_validate(data), actor="evaluator", reason="complete evaluated Task"
    )
    feedback = app.feedback(
        kind="success",
        title="Scoped edit pattern",
        project_id=project.id,
        task_id=task.id,
        context="One-page UI edit",
        actual="Only Page.tsx changed and tests passed",
        lesson="Use an explicit file allowlist and diff-scope check",
        evidence=["pytest:passed", "diff-scope:passed"],
    )

    assert feedback["type"] == "success"
    assert feedback["reflection"]["disposition"] == "sop_candidate"
    assert feedback["reflection"]["experience_id"] == feedback["id"]
    assert feedback["reflection"]["task_id"] == task.id
    assert "real evaluated Task" in feedback["reflection"]["reason"]
    updated_capability = app.capability_service.list()[0]
    assert updated_capability.experience_ids == [feedback["id"]]
    assert updated_capability.evidence == [task.id]
    assert updated_capability.status == capability.status
    assert updated_capability.metrics == capability.metrics
    rejected_feedback = app.feedback(
        kind="success",
        title="Alternative scoped-edit pattern",
        project_id=project.id,
        task_id=task.id,
        context="Second candidate",
        actual="The same evaluated Task supports another reviewable phrasing",
        lesson="Keep only the clearer SOP candidate",
        evidence=["pytest:passed"],
    )
    rejection = app.curate(
        rejected_feedback["reflection"]["id"],
        decision=CuratorDecision.REJECT,
        target_id=None,
        reason="duplicate candidate wording",
    )
    assert rejection == {
        "candidate_id": rejected_feedback["reflection"]["id"],
        "decision": "reject",
        "target_id": None,
        "resolved": True,
    }
    assert app.repositories["sop"].list() == []
    assert app.health()["counts"]["staging_candidates"] == 1
    resolution = app.curate(
        feedback["reflection"]["id"],
        decision=CuratorDecision.PROMOTE,
        target_id=None,
        reason="approve verified scoped-edit SOP",
    )
    promoted_capability = app.capability_service.list()[0]
    assert resolution["resolved"] is True
    assert app.repositories["sop"].get(resolution["target_id"])
    assert promoted_capability.sop_ids == [resolution["target_id"]]
    assert promoted_capability.status == capability.status
    assert promoted_capability.metrics == capability.metrics
    assert app.reflection_store.list() == []
    assert app.health()["counts"]["staging_candidates"] == 0
    restarted = build_application(tmp_path)
    assert feedback["reflection"]["id"] in {
        record.id for record in restarted.reflection_store.list_all()
    }


def test_unverified_success_persists_explicit_no_promotion_reason(tmp_path: Path) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Unverified Reflection",
        goal="Stay honest",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Collect evidence",
        actor="user",
    )
    created = app.create_task(
        request="Try a task",
        project_id=project.id,
        task_type="general_task",
        goal="Try",
        constraints=[],
        risk_level="low",
        acceptance_criteria=[],
        permissions=[],
        prohibited_actions=[],
    )

    feedback = app.feedback(
        kind="success",
        title="Unverified outcome",
        project_id=project.id,
        task_id=created["task"]["id"],
        context="User liked the output",
        actual="No test evidence was supplied",
        lesson="Verification is still needed",
        evidence=[],
    )

    assert feedback["reflection"]["disposition"] == "no_promotion"
    assert "not a completed passing Task" in feedback["reflection"]["reason"]
    experience = app.repositories["experience"].get(feedback["id"])
    assert experience.verification.status == "unverified"
    assert app.reflection_store.list() == []
    assert app.reflection_store.list_all()[0].status.value == "resolved"
    assert app.health()["status"] == "healthy"


def test_feedback_rejects_cross_project_task_without_persisting_experience(
    tmp_path: Path,
) -> None:
    app = build_application(tmp_path)
    first = app.create_project(
        name="First",
        goal="Own the Task",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Work",
        actor="user",
    )
    second = app.create_project(
        name="Second",
        goal="Must not receive foreign evidence",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Wait",
        actor="user",
    )
    created = app.create_task(
        request="Owned work",
        project_id=first.id,
        task_type="general",
        goal="Stay scoped",
        constraints=[],
        risk_level="low",
        acceptance_criteria=[],
        permissions=[],
        prohibited_actions=[],
    )

    with pytest.raises(ValueError, match="does not belong"):
        app.feedback(
            kind="success",
            title="Wrong project",
            project_id=second.id,
            task_id=created["task"]["id"],
            context="Mismatch",
            actual="Should not persist",
            lesson="Validate ownership",
            evidence=[],
        )

    assert app.repositories["experience"].list() == []


def test_missing_reflection_is_visible_and_recovers_on_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Recover reflection",
        goal="Keep positive feedback durable",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Record feedback",
        actor="user",
    )
    created = app.create_task(
        request="Attempt work",
        project_id=project.id,
        task_type="general",
        goal="Persist outcome",
        constraints=[],
        risk_level="low",
        acceptance_criteria=[],
        permissions=[],
        prohibited_actions=[],
    )

    def fail_once(_record) -> None:
        raise OSError("reflection storage unavailable")

    monkeypatch.setattr(app.reflection_store, "put", fail_once)
    with pytest.raises(OSError, match="reflection storage unavailable"):
        app.feedback(
            kind="success",
            title="Durable success",
            project_id=project.id,
            task_id=created["task"]["id"],
            context="Recovery fixture",
            actual="Experience was recorded first",
            lesson="Recover the reflection",
            evidence=[],
        )
    experience = app.repositories["experience"].list()[0]
    assert any(
        issue["kind"] == "missing_reflection" and issue["object_id"] == experience.id
        for issue in app.health()["issues"]
    )
    app.projection.close()
    monkeypatch.undo()

    restarted = build_application(tmp_path)

    assert restarted.reflection_store.list_all()[0].experience_id == experience.id
    assert restarted.health()["status"] == "healthy"


def test_restart_resumes_capability_evidence_after_mid_reflection_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = build_application(tmp_path)
    project, capability, task = create_verified_feedback(app)

    def fail_update(*_args, **_kwargs):
        raise OSError("capability update interrupted")

    monkeypatch.setattr(app.repositories["capability"], "update", fail_update)
    with pytest.raises(OSError, match="capability update interrupted"):
        app.feedback(
            kind="success",
            title="Recover evidence link",
            project_id=project.id,
            task_id=task.id,
            context="A reflection record is persisted before evidence linking",
            actual="The evaluated Task passed",
            lesson="Resume each missing link after restart",
            evidence=["pytest:passed"],
        )
    experience = app.repositories["experience"].list()[0]
    record = app.reflection_store.list()[0]
    assert record.linked_capability_ids == []
    app.projection.close()
    monkeypatch.undo()

    restarted = build_application(tmp_path)

    recovered_capability = restarted.repositories["capability"].get(capability.id)
    recovered_record = restarted.reflection_store.list()[0]
    assert recovered_capability.experience_ids == [experience.id]
    assert recovered_capability.evidence == [task.id]
    assert recovered_record.linked_capability_ids == [capability.id]


def test_restart_resumes_same_sop_after_promotion_link_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = build_application(tmp_path)
    project, capability, task = create_verified_feedback(app)
    feedback = app.feedback(
        kind="success",
        title="Recover SOP promotion",
        project_id=project.id,
        task_id=task.id,
        context="Promotion can stop after SOP creation",
        actual="The evaluated Task passed",
        lesson="Persist a stable SOP ID before applying promotion",
        evidence=["pytest:passed"],
    )
    original_update = app.repositories["capability"].update

    def fail_sop_link(item, *args, **kwargs):
        if item.sop_ids:
            raise OSError("SOP link interrupted")
        return original_update(item, *args, **kwargs)

    monkeypatch.setattr(app.repositories["capability"], "update", fail_sop_link)
    with pytest.raises(OSError, match="SOP link interrupted"):
        app.curate(
            feedback["reflection"]["id"],
            decision=CuratorDecision.PROMOTE,
            target_id=None,
            reason="approved durable promotion",
        )
    pending = app.reflection_store.list()[0]
    assert pending.target_id is not None
    assert [sop.id for sop in app.repositories["sop"].list()] == [pending.target_id]
    app.projection.close()
    monkeypatch.undo()

    restarted = build_application(tmp_path)

    assert [sop.id for sop in restarted.repositories["sop"].list()] == [pending.target_id]
    recovered = restarted.reflection_store.list_all()[0]
    assert recovered.status.value == "resolved"
    assert recovered.target_id == pending.target_id
    assert recovered.sop_linked_capability_ids == [capability.id]
    assert restarted.repositories["capability"].get(capability.id).sop_ids == [
        pending.target_id
    ]


def test_malformed_reflection_does_not_block_startup_and_is_health_visible(
    tmp_path: Path,
) -> None:
    malformed = tmp_path / "brain" / "07_staging" / "reflections" / "broken.yaml"
    malformed.parent.mkdir(parents=True)
    malformed.write_text("experience_id: not-a-valid-id\n", encoding="utf-8")

    app = build_application(tmp_path)

    assert app.reflection_store.list_all() == []
    assert any(
        issue["kind"] == "canonical_read_error"
        and issue["path"] == "07_staging/reflections/broken.yaml"
        for issue in app.health()["issues"]
    )
