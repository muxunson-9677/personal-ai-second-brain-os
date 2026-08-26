from datetime import datetime
from pathlib import Path

from adapters.index.projected_repository import ProjectedRepository
from adapters.index.sqlite import SQLiteProjection
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.layout import CanonicalLayout
from adapters.storage.repositories import YamlFileRepository
from core.domain.audit import AuditAction
from core.domain.capability import PreventionRule, RuleSeverity
from core.domain.experience import Decision, DecisionStatus, Experience, ExperienceType
from core.services.feedback import DecisionService, FeedbackService


def build_services(tmp_path: Path, fixed_time: datetime):
    brain = tmp_path / "brain"
    audit = JsonlAuditRepository(brain / "99_system" / "audit")
    projection = SQLiteProjection(tmp_path / "data" / "brain.sqlite")
    experiences_base = YamlFileRepository(
        Experience, CanonicalLayout(brain), audit, clock=lambda: fixed_time
    )
    rules_base = YamlFileRepository(
        PreventionRule, CanonicalLayout(brain), audit, clock=lambda: fixed_time
    )
    decisions_base = YamlFileRepository(
        Decision, CanonicalLayout(brain), audit, clock=lambda: fixed_time
    )
    feedback = FeedbackService(
        experience_repository=ProjectedRepository(experiences_base, projection),
        rule_repository=ProjectedRepository(rules_base, projection),
        clock=lambda: fixed_time,
    )
    decisions = DecisionService(
        decision_repository=ProjectedRepository(decisions_base, projection),
        clock=lambda: fixed_time,
    )
    return feedback, decisions, experiences_base, rules_base, decisions_base, audit


def test_error_feedback_creates_origin_linked_rule_and_audit(
    tmp_path: Path, fixed_time: datetime
) -> None:
    feedback, _, experiences, rules, _, audit = build_services(tmp_path, fixed_time)

    result = feedback.record_error(
        title="Single-page edit touched Sidebar",
        project_id="prj_0123456789abcdef0123456789abcdef",
        task_id="task_0123456789abcdef0123456789abcdef",
        context="Editing one content page",
        expected="Only change the target page",
        actual="Sidebar also changed",
        root_causes=[],
        resolution="Restore Sidebar and enforce a file allowlist",
        lesson="Do not touch locked files",
        rule_name="Locked files are out of scope",
        rule_text="Do not modify locked files without explicit authorization.",
        task_types=["ui_page_edit"],
        keywords=["sidebar", "locked"],
        severity=RuleSeverity.VETO,
        actor="user",
    )

    experience = experiences.get(result.experience_id)
    rule = rules.get(result.rule_id)

    assert experience.type is ExperienceType.ERROR
    assert experience.project_id == "prj_0123456789abcdef0123456789abcdef"
    assert experience.task_id == "task_0123456789abcdef0123456789abcdef"
    assert experience.root_causes == []
    assert experience.prevention_rule_ids == [rule.id]
    assert rule.origin_experience_id == experience.id
    assert rule.trigger.task_types == ["ui_page_edit"]
    assert rule.severity is RuleSeverity.VETO
    assert [event.action for event in audit.query(object_id=experience.id)] == [
        AuditAction.CREATE,
        AuditAction.UPDATE,
    ]
    assert [event.action for event in audit.query(object_id=rule.id)] == [
        AuditAction.CREATE
    ]


def test_success_feedback_persists_observed_experience_without_fake_capability(
    tmp_path: Path, fixed_time: datetime
) -> None:
    feedback, _, experiences, _, _, _ = build_services(tmp_path, fixed_time)

    success = feedback.record_success(
        title="Scoped UI edit passed",
        project_id="prj_0123456789abcdef0123456789abcdef",
        task_id="task_0123456789abcdef0123456789abcdef",
        context="Edited one page",
        actual="Only allowlisted files changed and tests passed",
        lesson="Keep the file allowlist",
        evidence=["pytest:passed", "diff-scope:passed"],
        verification_status="passed",
        actor="user",
    )

    persisted = experiences.get(success.id)
    assert persisted.type is ExperienceType.SUCCESS
    assert persisted.verification is not None
    assert persisted.verification.evidence == ["pytest:passed", "diff-scope:passed"]


def test_decision_supersession_preserves_both_versions_and_active_choice(
    tmp_path: Path, fixed_time: datetime
) -> None:
    _, service, _, _, decisions, _ = build_services(tmp_path, fixed_time)
    first = service.create(
        project_id="prj_0123456789abcdef0123456789abcdef",
        question="Storage truth?",
        decision="SQLite is canonical",
        reasons=["Initial assumption"],
        actor="user",
    )

    replacement = service.supersede(
        first.id,
        decision="Files are canonical; SQLite is projection",
        reasons=["Constitution"],
        actor="user",
    )

    superseded = decisions.get(first.id)
    assert superseded.status is DecisionStatus.SUPERSEDED
    assert superseded.superseded_by == replacement.id
    assert decisions.get(replacement.id).status is DecisionStatus.ACTIVE
