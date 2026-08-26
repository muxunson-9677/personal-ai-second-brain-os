from datetime import datetime
from pathlib import Path

from adapters.agents.manual import ManualHandoffAdapter
from adapters.index.projected_repository import ProjectedRepository
from adapters.index.sqlite import SQLiteProjection
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.layout import CanonicalLayout
from adapters.storage.repositories import YamlFileRepository
from core.domain.capability import Capability, PreventionRule, RuleSeverity
from core.domain.common import Provenance
from core.domain.experience import Decision, DecisionStatus, Experience
from core.domain.knowledge import Knowledge, KnowledgeStatus, KnowledgeType
from core.domain.project import Project, RiskLevel, Task
from core.domain.runtime import ContextPack
from core.services.feedback import FeedbackService
from core.services.projects import ProjectService
from core.services.runtime import ContextCompiler, TaskRuntime


def repositories(root: Path, fixed_time: datetime):
    brain = root / "brain"
    audit = JsonlAuditRepository(brain / "99_system" / "audit")
    layout = CanonicalLayout(brain)
    projection = SQLiteProjection(root / "data" / "brain.sqlite")

    def projected(model):
        canonical = YamlFileRepository(model, layout, audit, clock=lambda: fixed_time)
        return ProjectedRepository(canonical, projection)

    return {
        "brain": brain,
        "projection": projection,
        "project": projected(Project),
        "task": projected(Task),
        "decision": projected(Decision),
        "experience": projected(Experience),
        "rule": projected(PreventionRule),
        "knowledge": projected(Knowledge),
        "capability": projected(Capability),
        "context": projected(ContextPack),
    }


def project_fixture(repos, fixed_time: datetime):
    service = ProjectService(
        project_repository=repos["project"],
        task_repository=repos["task"],
        decision_repository=repos["decision"],
        experience_repository=repos["experience"],
        clock=lambda: fixed_time,
    )
    project = service.create(
        name="Second Brain",
        goal="Ship V1 without collateral edits",
        current_state="M8",
        constraints=["Files are canonical"],
        locked_items=["Sidebar.tsx"],
        next_recommended_action="Compile task context",
        actor="user",
    )
    decision = Decision(
        id="dec_0123456789abcdef0123456789abcdef",
        project_id=project.id,
        question="What is the storage truth?",
        decision="Files are canonical; SQLite is rebuildable",
        reasons=["Constitution"],
        status=DecisionStatus.ACTIVE,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=Provenance(actor="user", reason="fixture"),
    )
    repos["decision"].create(decision, actor="user", reason="fixture")
    service.update_memory(
        project.id,
        current_state="M8",
        recent_work=["M7 complete"],
        decision_ids=[decision.id],
        pending_task_ids=[],
        experience_ids=[],
        last_session_summary="Project can resume after restart",
        next_recommended_action="Compile task context",
        actor="user",
    )
    return repos["project"].get(project.id), decision


def compiler(repos, fixed_time: datetime) -> ContextCompiler:
    return ContextCompiler(
        project_repository=repos["project"],
        task_repository=repos["task"],
        decision_repository=repos["decision"],
        experience_repository=repos["experience"],
        rule_repository=repos["rule"],
        knowledge_repository=repos["knowledge"],
        capability_repository=repos["capability"],
        context_repository=repos["context"],
        index=repos["projection"],
        clock=lambda: fixed_time,
    )


def test_golden_c_error_rule_protects_later_similar_task_after_cold_restart(
    tmp_path: Path, fixed_time: datetime
) -> None:
    repos = repositories(tmp_path, fixed_time)
    project, decision = project_fixture(repos, fixed_time)
    tasks = TaskRuntime(
        task_repository=repos["task"],
        project_repository=repos["project"],
        clock=lambda: fixed_time,
    )
    failed_task = tasks.create_task(
        request="Edit the settings page only",
        project_id=project.id,
        task_type="ui_page_edit",
        goal="Change settings without touching Sidebar",
        constraints=["Keep navigation unchanged"],
        risk_level=RiskLevel.MEDIUM,
        actor="user",
    )
    feedback = FeedbackService(
        experience_repository=repos["experience"],
        rule_repository=repos["rule"],
        clock=lambda: fixed_time,
    )
    result = feedback.record_error(
        title="Single-page edit touched Sidebar",
        project_id=project.id,
        task_id=failed_task.id,
        context="Editing one content page",
        expected="Only change the target page",
        actual="Sidebar also changed",
        root_causes=["No file allowlist"],
        resolution="Restore Sidebar and enforce a file allowlist",
        lesson="Do not touch locked files",
        rule_name="Locked files are out of scope",
        rule_text="Do not modify locked files without explicit authorization.",
        task_types=["ui_page_edit"],
        keywords=["sidebar", "locked"],
        severity=RuleSeverity.VETO,
        actor="user",
    )

    restarted = repositories(tmp_path, fixed_time)
    restarted_tasks = TaskRuntime(
        task_repository=restarted["task"],
        project_repository=restarted["project"],
        clock=lambda: fixed_time,
    )
    similar = restarted_tasks.create_task(
        request="Update the profile page while keeping the locked sidebar unchanged",
        project_id=project.id,
        task_type="ui_page_edit",
        goal="Make a scoped UI edit",
        constraints=[],
        risk_level=RiskLevel.MEDIUM,
        actor="user",
    )
    context = compiler(restarted, fixed_time).compile(
        similar.id,
        actor="runtime",
        size_budget=12,
        acceptance_criteria=["Sidebar remains byte-identical"],
        permissions=["Edit Profile.tsx"],
        prohibited_actions=[],
    )

    assert context.relevant_rule_ids == [result.rule_id]
    assert context.relevant_error_ids == [result.experience_id]
    assert context.relevant_experience_ids == [result.experience_id]
    assert context.relevant_decision_ids == [decision.id]
    assert "Do not modify locked files without explicit authorization." in context.prohibited_actions
    assert "LOCK: Sidebar.tsx" in context.prohibited_actions
    selection = next(item for item in context.selections if item.object_id == result.rule_id)
    assert {"project_match", "task_type_match", "keyword_match", "veto_rule"} <= set(
        selection.reasons
    )
    assert restarted["context"].get(context.id) == context
    assert restarted["task"].get(similar.id).context_pack_id == context.id

    unrelated = restarted_tasks.create_task(
        request="Transcribe an interview recording",
        project_id=project.id,
        task_type="audio_transcription",
        goal="Produce a transcript",
        constraints=[],
        risk_level=RiskLevel.LOW,
        actor="user",
    )
    unrelated_context = compiler(restarted, fixed_time).compile(
        unrelated.id,
        actor="runtime",
        size_budget=12,
        acceptance_criteria=["Transcript exists"],
        permissions=["Read audio"],
        prohibited_actions=[],
    )
    assert result.rule_id not in unrelated_context.relevant_rule_ids
    assert result.experience_id not in unrelated_context.relevant_experience_ids


def test_context_is_bounded_explainable_and_does_not_dump_the_brain(
    tmp_path: Path, fixed_time: datetime
) -> None:
    repos = repositories(tmp_path, fixed_time)
    project, _ = project_fixture(repos, fixed_time)
    for number in range(8):
        item = Knowledge(
            id=f"knw_{number:032x}",
            type=KnowledgeType.BEST_PRACTICE,
            title=f"Sidebar policy {number}",
            summary="Keep sidebar edits scoped",
            body="Sidebar changes require explicit authorization.",
            domains=["ui"],
            keywords=["sidebar", "scope"],
            sources=["src_0123456789abcdef0123456789abcdef"],
            confidence=0.9,
            status=KnowledgeStatus.VERIFIED,
            importance=10 - number,
            created_at=fixed_time,
            updated_at=fixed_time,
            provenance=Provenance(actor="user", reason="fixture"),
        )
        repos["knowledge"].create(item, actor="user", reason="fixture")
    task = TaskRuntime(
        task_repository=repos["task"],
        project_repository=repos["project"],
        clock=lambda: fixed_time,
    ).create_task(
        request="Change sidebar colors",
        project_id=project.id,
        task_type="ui_page_edit",
        goal="Update sidebar appearance",
        constraints=[],
        risk_level=RiskLevel.LOW,
        actor="user",
    )

    context = compiler(repos, fixed_time).compile(
        task.id,
        actor="runtime",
        size_budget=3,
        acceptance_criteria=["Colors match spec"],
        permissions=["Edit theme tokens"],
        prohibited_actions=[],
    )

    assert context.size_budget == 3
    assert len(context.selections) == 3
    assert len(context.relevant_knowledge_ids) == 2
    assert context.excluded_counts["knowledge"] == 6
    knowledge_selections = [
        selection
        for selection in context.selections
        if selection.object_id in context.relevant_knowledge_ids
    ]
    assert all("full_text_match" in selection.reasons for selection in knowledge_selections)
    assert context.relevant_knowledge_ids == [
        "knw_00000000000000000000000000000000",
        "knw_00000000000000000000000000000001",
    ]


def test_manual_handoff_exports_agent_neutral_execution_package(
    tmp_path: Path, fixed_time: datetime
) -> None:
    repos = repositories(tmp_path, fixed_time)
    project, _ = project_fixture(repos, fixed_time)
    task = TaskRuntime(
        task_repository=repos["task"],
        project_repository=repos["project"],
        clock=lambda: fixed_time,
    ).create_task(
        request="Prepare a scoped settings edit",
        project_id=project.id,
        task_type="ui_page_edit",
        goal="Update settings safely",
        constraints=["Preserve navigation"],
        risk_level=RiskLevel.MEDIUM,
        actor="user",
    )
    runtime = compiler(repos, fixed_time)
    context = runtime.compile(
        task.id,
        actor="runtime",
        size_budget=5,
        acceptance_criteria=["Settings test passes"],
        permissions=["Edit Settings.tsx"],
        prohibited_actions=["Do not publish"],
    )
    package = runtime.execution_package(task.id, context.id)

    path = ManualHandoffAdapter(tmp_path / "outputs").export(package)
    text = path.read_text(encoding="utf-8")

    assert package.status == "ready_for_handoff"
    assert path.name == "execution-package.md"
    assert "Ready for handoff" in text
    assert "Any compatible agent" in text
    assert "LOCK: Sidebar.tsx" in text
    assert "Settings test passes" in text
    assert "Edit Settings.tsx" in text
    assert "Do not publish" in text
    assert "executed successfully" not in text.casefold()
    assert "codex" not in text.casefold()
