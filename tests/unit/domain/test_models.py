from datetime import datetime

import pytest
from pydantic import ValidationError

from core.domain.audit import AuditAction, AuditEvent, AuditOutcome
from core.domain.capability import (
    Capability,
    CapabilityMaturity,
    CapabilityStatus,
    PreventionRule,
    RuleSeverity,
    RuleTrigger,
    Skill,
    SkillStatus,
    SOP,
)
from core.domain.common import Provenance
from core.domain.experience import (
    Decision,
    DecisionStatus,
    Experience,
    ExperienceType,
    Impact,
    VerificationRecord,
)
from core.domain.knowledge import (
    ConflictState,
    Knowledge,
    KnowledgeStatus,
    KnowledgeType,
    Validity,
)
from core.domain.project import Project, ProjectStatus, RiskLevel, Task, TaskStatus
from core.domain.runtime import (
    AgentDefinition,
    AvailabilityStatus,
    ContextPack,
    ContextSelection,
    Job,
    JobStage,
    JobState,
    ToolDefinition,
)
from core.domain.source import Source, SourceProcessingStatus, SourceStatus, SourceType

IDS = {
    "src": "src_0123456789abcdef0123456789abcdef",
    "knw": "knw_0123456789abcdef0123456789abcdef",
    "exp": "exp_0123456789abcdef0123456789abcdef",
    "dec": "dec_0123456789abcdef0123456789abcdef",
    "rule": "rule_0123456789abcdef0123456789abcdef",
    "sop": "sop_0123456789abcdef0123456789abcdef",
    "skill": "skill_0123456789abcdef0123456789abcdef",
    "cap": "cap_0123456789abcdef0123456789abcdef",
    "prj": "prj_0123456789abcdef0123456789abcdef",
    "task": "task_0123456789abcdef0123456789abcdef",
    "ctx": "ctx_0123456789abcdef0123456789abcdef",
    "agent": "agent_0123456789abcdef0123456789abcdef",
    "tool": "tool_0123456789abcdef0123456789abcdef",
    "audit": "audit_0123456789abcdef0123456789abcdef",
    "job": "job_0123456789abcdef0123456789abcdef",
}


def provenance(*source_ids: str) -> Provenance:
    return Provenance(actor="user", source_ids=list(source_ids), reason="test")


def common(fixed_time: datetime) -> dict[str, object]:
    return {
        "created_at": fixed_time,
        "updated_at": fixed_time,
        "provenance": provenance(),
    }


def test_source_and_knowledge_keep_raw_processing_and_provenance(
    fixed_time: datetime,
) -> None:
    source = Source(
        id=IDS["src"],
        type=SourceType.ARTICLE,
        title="Agent article",
        local_path="brain/01_raw/articles/hash/article.md",
        ingested_at=fixed_time,
        content_hash="a" * 64,
        mime_type="text/markdown",
        processing=SourceProcessingStatus(parsed=True),
        status=SourceStatus.ACTIVE,
        **common(fixed_time),
    )
    knowledge = Knowledge(
        id=IDS["knw"],
        type=KnowledgeType.CONCEPT,
        title="Context engineering",
        summary="Select relevant context.",
        body="Context is selected within a bounded budget.",
        sources=[source.id],
        confidence=0.9,
        status=KnowledgeStatus.VERIFIED,
        validity=Validity(stale=False),
        conflict_state=ConflictState.NONE,
        **common(fixed_time),
    )

    assert source.processing.parsed is True
    assert knowledge.sources == [source.id]

    with pytest.raises(ValidationError):
        Knowledge(
            id=IDS["knw"],
            type=KnowledgeType.CONCEPT,
            title="Source-less",
            summary="Invalid",
            body="Invalid",
            sources=[],
            confidence=0.5,
            status=KnowledgeStatus.CANDIDATE,
            **common(fixed_time),
        )


def test_experience_and_decision_capture_observed_and_chosen_state(
    fixed_time: datetime,
) -> None:
    experience = Experience(
        id=IDS["exp"],
        type=ExperienceType.ERROR,
        title="Sidebar changed outside scope",
        project_id=IDS["prj"],
        task_id=IDS["task"],
        context="Editing one content page",
        expected="Only content changes",
        actual="Sidebar changed",
        impact=Impact.MEDIUM,
        root_causes=["scope_not_enforced"],
        resolution="Restore Sidebar and add an allowlist",
        verification=VerificationRecord(status="passed", evidence=["test_scope"]),
        lessons=["Enforce file scope"],
        sources=[IDS["task"]],
        status="active",
        **common(fixed_time),
    )
    decision = Decision(
        id=IDS["dec"],
        project_id=IDS["prj"],
        question="May Sidebar change?",
        decision="No",
        reasons=["Sidebar is locked"],
        alternatives=["Refactor together"],
        rejected_because=["Out of scope"],
        status=DecisionStatus.ACTIVE,
        **common(fixed_time),
    )

    assert experience.expected != experience.actual
    assert decision.status is DecisionStatus.ACTIVE


def test_rule_sop_and_skill_are_distinct_objects(fixed_time: datetime) -> None:
    rule = PreventionRule(
        id=IDS["rule"],
        name="Do not modify locked files",
        trigger=RuleTrigger(task_types=["ui_page_edit"], keywords=["sidebar"]),
        conditions={"locked_files_exist": True},
        rule="Do not change LOCK files without explicit authorization.",
        severity=RuleSeverity.VETO,
        origin_experience_id=IDS["exp"],
        verification_method="git_diff_scope",
        status="active",
        **common(fixed_time),
    )
    sop = SOP(
        id=IDS["sop"],
        name="Single-page UI change",
        purpose="Change one page safely",
        inputs=["target_page"],
        steps=["inspect", "allowlist", "implement", "verify"],
        veto_rule_ids=[rule.id],
        outputs=["changed_files"],
        success_criteria=["no_out_of_scope_change"],
        status="active",
        **common(fixed_time),
    )
    skill = Skill(
        id=IDS["skill"],
        name="safe-ui-page-edit",
        description="Executable package for scoped UI changes",
        package_path="brain/05_capabilities/skills/safe-ui-page-edit",
        sop_ids=[sop.id],
        inputs=["repository", "target_page"],
        outputs=["changed_files", "test_report"],
        test_paths=["tests/test_scope.py"],
        status=SkillStatus.TESTED,
        **common(fixed_time),
    )

    assert rule.origin_experience_id == IDS["exp"]
    assert skill.sop_ids == [sop.id]


def test_verified_capability_requires_real_evidence_and_timestamp(
    fixed_time: datetime,
) -> None:
    base = {
        "id": IDS["cap"],
        "name": "Product audit",
        "description": "Audit a product experience",
        "inputs": ["repository"],
        "outputs": ["audit_report"],
        "knowledge_ids": [IDS["knw"]],
        "experience_ids": [IDS["exp"]],
        "sop_ids": [IDS["sop"]],
        "skill_ids": [IDS["skill"]],
        "evidence": [IDS["task"]],
        "maturity": CapabilityMaturity.L4,
        "status": CapabilityStatus.VERIFIED,
        "last_verified": fixed_time,
        **common(fixed_time),
    }
    capability = Capability(**base)
    assert capability.evidence == [IDS["task"]]

    with pytest.raises(ValidationError, match="evidence"):
        Capability(**{**base, "evidence": []})


def test_project_and_task_keep_resume_and_execution_state(fixed_time: datetime) -> None:
    task = Task(
        id=IDS["task"],
        request="Continue project",
        project_id=IDS["prj"],
        task_type="project_resume",
        goal="Restore working context",
        risk_level=RiskLevel.LOW,
        status=TaskStatus.PENDING,
        **common(fixed_time),
    )
    project = Project(
        id=IDS["prj"],
        name="Second Brain",
        goal="Reach V1",
        current_state="M1",
        constraints=["Files are canonical"],
        locked_items=["CONSTITUTION.md"],
        active_task_ids=[task.id],
        pending_task_ids=[task.id],
        decision_ids=[IDS["dec"]],
        experience_ids=[IDS["exp"]],
        next_recommended_action="Implement canonical storage",
        status=ProjectStatus.ACTIVE,
        **common(fixed_time),
    )

    assert project.pending_task_ids == [task.id]


def test_context_pack_records_relevance_reasons(fixed_time: datetime) -> None:
    selection = ContextSelection(
        object_id=IDS["rule"],
        object_version=1,
        score=87,
        reasons=["project_match", "task_type_match", "veto_rule"],
    )
    context = ContextPack(
        id=IDS["ctx"],
        task_id=IDS["task"],
        project_id=IDS["prj"],
        relevant_rule_ids=[IDS["rule"]],
        selections=[selection],
        acceptance_criteria=["no Sidebar changes"],
        prohibited_actions=["modify locked files"],
        policy_version="v1",
        size_budget=20,
        status="compiled",
        **common(fixed_time),
    )

    assert context.selections[0].reasons[-1] == "veto_rule"


def test_agent_tool_and_job_are_neutral_and_recoverable(fixed_time: datetime) -> None:
    agent = AgentDefinition(
        id=IDS["agent"],
        name="Manual handoff",
        adapter="manual_handoff",
        supported_inputs=["execution_package_markdown"],
        supported_outputs=["manual_result"],
        status=AvailabilityStatus.AVAILABLE,
        **common(fixed_time),
    )
    tool = ToolDefinition(
        id=IDS["tool"],
        name="filesystem",
        description="Local filesystem access",
        permissions=["read", "write_scoped"],
        has_side_effects=True,
        status=AvailabilityStatus.AVAILABLE,
        **common(fixed_time),
    )
    job = Job(
        id=IDS["job"],
        kind="ingestion",
        source_id=IDS["src"],
        stage=JobStage.PARSE,
        state=JobState.FAILED,
        attempts=1,
        retryable=True,
        last_error="parser unavailable",
        status="active",
        **common(fixed_time),
    )

    assert agent.adapter != "codex"
    assert tool.has_side_effects is True
    assert job.retryable is True


def test_audit_event_tracks_versions_hashes_and_reason(fixed_time: datetime) -> None:
    event = AuditEvent(
        id=IDS["audit"],
        actor="user",
        action=AuditAction.UPDATE,
        object_type="knowledge",
        object_id=IDS["knw"],
        reason="Correct a source-backed claim",
        source_ids=[IDS["src"]],
        before_version=1,
        after_version=2,
        before_hash="a" * 64,
        after_hash="b" * 64,
        outcome=AuditOutcome.SUCCEEDED,
        correlation_id="corr-test",
        status="recorded",
        **common(fixed_time),
    )

    assert event.before_version == 1
    assert event.after_hash != event.before_hash
