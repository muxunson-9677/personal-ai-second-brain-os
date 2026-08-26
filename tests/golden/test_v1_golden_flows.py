from __future__ import annotations

import hashlib
from pathlib import Path

from adapters.storage.atomic import atomic_write_text
from application.composition import build_application
from core.domain.common import Provenance, utc_now
from core.domain.curation import CuratorDecision
from core.domain.experience import DecisionStatus
from core.domain.project import Task, TaskStatus
from core.services.curation import KnowledgeMatcher


def complete_task(app, task_id: str) -> Task:
    task = app.repositories["task"].get(task_id)
    now = max(utc_now(), task.updated_at)
    data = task.model_dump(mode="python")
    data.update(
        version=task.version + 1,
        updated_at=now,
        status=TaskStatus.COMPLETED,
        completed_at=now,
        evaluation={"passed": True, "evidence": ["pytest:passed"]},
        provenance=Provenance(
            actor="evaluator", source_ids=[task.id], reason="golden evaluation passed"
        ),
    )
    return app.repositories["task"].update(
        Task.model_validate(data), actor="evaluator", reason="complete golden Task"
    )


def canonical_hashes(brain: Path) -> dict[str, str]:
    paths = [
        path
        for path in brain.rglob("*")
        if path.is_file()
        and "09_outputs" not in path.parts
        and "locks" not in path.parts
    ]
    return {
        path.relative_to(brain).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(paths)
    }


def test_golden_a_ingestion_provenance_dedup_related_curation_and_search(
    tmp_path: Path,
) -> None:
    first_path = tmp_path / "article-a.md"
    first_path.write_text(
        "# Compounding Memory\n\nCanonical files preserve durable agent memory.\n",
        encoding="utf-8",
    )
    related_path = tmp_path / "article-b.md"
    related_path.write_text(
        "# Compounding Memory\n\nCanonical files preserve durable agent memory.\n\nA rebuildable index enables search.\n",
        encoding="utf-8",
    )
    app = build_application(tmp_path)

    first = app.ingest(str(first_path), kind="file", promote=True)
    duplicate = app.ingest(str(first_path), kind="file", promote=False)
    related = app.ingest(str(related_path), kind="file", promote=False)
    knowledge_id = first["curation"][0]["knowledge_id"]
    candidate = app.staging_store.get(related["candidate_ids"][0])
    current = app.repositories["knowledge"].get(knowledge_id)
    recommendation = KnowledgeMatcher().recommend(candidate, [current])

    assert duplicate["deduplicated"] is True
    assert duplicate["source_id"] == first["source_id"]
    assert len(app.repositories["source"].list()) == 2
    assert (tmp_path / app.repositories["source"].get(first["source_id"]).local_path).is_file()
    assert (tmp_path / app.repositories["source"].get(related["source_id"]).local_path).is_file()
    assert recommendation.decision is CuratorDecision.ASK_USER
    merged = app.curate(
        candidate.id,
        decision=CuratorDecision.MERGE,
        target_id=knowledge_id,
        reason="golden explicit merge",
    )
    knowledge = app.repositories["knowledge"].get(knowledge_id)
    assert merged["knowledge_version"] == 2
    assert len(app.repositories["knowledge"].list()) == 1
    assert knowledge.sources == sorted([first["source_id"], related["source_id"]])
    assert all(app.repositories["source"].get(source_id) for source_id in knowledge.sources)
    assert any(
        hit["object_id"] == knowledge_id for hit in app.search("compounding")
    )


def test_golden_b_error_rule_enters_next_similar_context_after_restart(
    tmp_path: Path,
) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Error Immunity",
        goal="Never repeat collateral edits",
        current_state="active",
        constraints=["Keep scope explicit"],
        locked_items=["Sidebar.tsx"],
        next_recommended_action="Retry safely",
        actor="user",
    )
    failed = app.create_task(
        request="Edit a profile page",
        project_id=project.id,
        task_type="ui_page_edit",
        goal="Only edit Profile.tsx",
        constraints=[],
        risk_level="medium",
        acceptance_criteria=[],
        permissions=["Edit Profile.tsx"],
        prohibited_actions=[],
    )
    feedback = app.feedback(
        kind="error",
        title="Sidebar changed during page edit",
        project_id=project.id,
        task_id=failed["task"]["id"],
        context="Single-page UI change",
        expected="Only Profile.tsx changes",
        actual="Sidebar.tsx also changed",
        root_causes=["No allowlist"],
        resolution="Restore Sidebar and require allowlist",
        lesson="Protect locked files",
        rule_name="Protect locked Sidebar",
        rule_text="Do not modify Sidebar without explicit approval.",
        task_types=["ui_page_edit"],
        keywords=["sidebar", "locked"],
        severity="veto",
    )
    app.projection.engine.dispose()

    restarted = build_application(tmp_path)
    similar = restarted.create_task(
        request="Change the locked sidebar-adjacent page without touching sidebar",
        project_id=project.id,
        task_type="ui_page_edit",
        goal="Make a safe page edit",
        constraints=[],
        risk_level="medium",
        acceptance_criteria=["Sidebar is unchanged"],
        permissions=["Edit Page.tsx"],
        prohibited_actions=[],
    )
    unrelated = restarted.create_task(
        request="Transcribe an interview",
        project_id=project.id,
        task_type="audio_transcription",
        goal="Create transcript",
        constraints=[],
        risk_level="low",
        acceptance_criteria=[],
        permissions=["Read audio"],
        prohibited_actions=[],
    )

    assert feedback["rule_id"] in similar["context"]["relevant_rule_ids"]
    assert feedback["experience_id"] in similar["context"]["relevant_error_ids"]
    assert "Do not modify Sidebar without explicit approval." in similar["context"]["prohibited_actions"]
    assert feedback["rule_id"] not in unrelated["context"]["relevant_rule_ids"]
    experience = restarted.repositories["experience"].get(feedback["experience_id"])
    assert experience.project_id == project.id
    assert restarted.audit_repository.query(object_id=feedback["rule_id"])


def test_golden_c_positive_feedback_stages_reviewable_pattern(tmp_path: Path) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Positive Reflection",
        goal="Compound verified success",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Reflect",
        actor="user",
    )
    capability = app.capability_service.register(
        actor="user",
        name="Verified scoped editing",
        description="Apply a constrained UI change with proof",
    )
    created = app.create_task(
        request="Perform a verified scoped edit",
        project_id=project.id,
        task_type="ui_page_edit",
        goal="Pass scope checks",
        constraints=[],
        risk_level="low",
        acceptance_criteria=["Tests pass"],
        permissions=["Edit Page.tsx"],
        prohibited_actions=[],
        required_capability_ids=[capability.id],
    )
    task = complete_task(app, created["task"]["id"])

    result = app.feedback(
        kind="success",
        title="Scoped edit succeeded",
        project_id=project.id,
        task_id=task.id,
        context="Verified UI edit",
        actual="Tests and diff-scope passed",
        lesson="Use file allowlist and diff-scope check",
        evidence=["pytest:passed", "diff-scope:passed"],
    )

    assert result["type"] == "success"
    assert result["reflection"]["disposition"] == "sop_candidate"
    assert app.reflection_store.list()[0].experience_id == result["id"]
    updated_capability = app.capability_service.list()[0]
    assert updated_capability.experience_ids == [result["id"]]
    assert updated_capability.evidence == [task.id]
    assert updated_capability.status == capability.status
    assert updated_capability.metrics == capability.metrics


def test_golden_d_project_resume_restores_complete_memory_after_restart(
    tmp_path: Path,
) -> None:
    app = build_application(tmp_path)
    project = app.create_project(
        name="Durable Project",
        goal="Resume completely",
        current_state="M10",
        constraints=["Files are canonical"],
        locked_items=["CONSTITUTION.md"],
        next_recommended_action="Run final gates",
        actor="user",
    )
    decision = app.decision_service.create(
        project_id=project.id,
        question="Storage truth?",
        decision="Files",
        reasons=["Constitution"],
        actor="user",
    )
    task = app.create_task(
        request="Run final gates",
        project_id=project.id,
        task_type="verification",
        goal="Verify V1",
        constraints=[],
        risk_level="low",
        acceptance_criteria=[],
        permissions=[],
        prohibited_actions=[],
    )["task"]
    app.project_service.update_memory(
        project.id,
        current_state="M10 hardening",
        recent_work=["M9 complete"],
        decision_ids=[decision.id],
        pending_task_ids=[task["id"]],
        experience_ids=[],
        last_session_summary="Interfaces are working",
        next_recommended_action="Run final gates",
        actor="user",
    )
    app.projection.engine.dispose()

    resume = build_application(tmp_path).continue_project("durable project")

    assert resume["goal"] == "Resume completely"
    assert resume["current_state"] == "M10 hardening"
    assert resume["recent_work"] == ["M9 complete"]
    assert resume["active_decisions"][0]["status"] == DecisionStatus.ACTIVE.value
    assert resume["constraints"] == ["Files are canonical"]
    assert resume["locked_items"] == ["CONSTITUTION.md"]
    assert resume["pending_tasks"][0]["id"] == task["id"]
    assert resume["next_recommended_action"] == "Run final gates"


def test_golden_e_knowledge_history_and_rollback_are_audited(tmp_path: Path) -> None:
    article = tmp_path / "rollback.md"
    article.write_text("# Rollback\n\nVersion one body.\n", encoding="utf-8")
    app = build_application(tmp_path)
    result = app.ingest(str(article), kind="file", promote=True)
    identifier = result["curation"][0]["knowledge_id"]
    repository = app.repositories["knowledge"]
    first = repository.get(identifier)
    data = first.model_dump(mode="python")
    data.update(
        version=2,
        updated_at=utc_now(),
        body="Version two body.",
        provenance=Provenance(
            actor="user", source_ids=first.sources, reason="golden update"
        ),
    )
    repository.update(
        type(first).model_validate(data), actor="user", reason="golden update"
    )

    restored = repository.restore(
        identifier, 1, actor="user", reason="golden rollback"
    )

    assert restored.version == 3
    assert restored.body == first.body
    assert [item.version for item in repository.history(identifier)] == [1, 2, 3]
    assert app.audit_repository.query(object_id=identifier)[-1].action.value == "rollback"


class DeterministicTestAdapter:
    def __init__(self, output: Path) -> None:
        self.output = output

    def export(self, package) -> Path:
        atomic_write_text(self.output, f"task={package.task_id}\nstatus={package.status}\n")
        return self.output


def test_golden_f_agent_adapter_and_optional_interfaces_do_not_own_memory(
    tmp_path: Path,
) -> None:
    app = build_application(tmp_path)
    created = app.create_task(
        request="Prepare agent-neutral handoff",
        project_id=None,
        task_type="general_task",
        goal="Export a package",
        constraints=[],
        risk_level="low",
        acceptance_criteria=["Package is readable"],
        permissions=["Read context"],
        prohibited_actions=[],
    )
    package = app.context_compiler.execution_package(
        created["task"]["id"], created["context"]["id"]
    )
    before = canonical_hashes(tmp_path / "brain")

    manual_path = app.handoff_adapter.export(package)
    test_path = DeterministicTestAdapter(tmp_path / "deterministic.txt").export(package)

    assert manual_path.is_file()
    assert test_path.is_file()
    assert package.status == "ready_for_handoff"
    assert canonical_hashes(tmp_path / "brain") == before
