from datetime import datetime
from pathlib import Path

import pytest

from adapters.index.projected_repository import ProjectedRepository
from adapters.index.sqlite import SQLiteProjection
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.capability_packages import FileSkillPackageStore
from adapters.storage.layout import CanonicalLayout
from adapters.storage.repositories import YamlFileRepository
from core.domain.capability import (
    Capability,
    CapabilityMaturity,
    CapabilityStatus,
    Skill,
    SkillStatus,
    SOP,
)
from core.domain.common import Provenance
from core.domain.experience import Experience, ExperienceType
from core.domain.knowledge import Knowledge, KnowledgeStatus, KnowledgeType
from core.domain.project import RiskLevel, Task, TaskStatus
from core.domain.runtime import AvailabilityStatus, ToolDefinition
from core.services.capabilities import CapabilityService, CapabilityVerificationError


def repository(model_type, brain: Path, audit, projection, fixed_time):
    base = YamlFileRepository(
        model_type, CanonicalLayout(brain), audit, clock=lambda: fixed_time
    )
    return ProjectedRepository(base, projection), base


def build_registry(tmp_path: Path, fixed_time: datetime):
    brain = tmp_path / "brain"
    audit = JsonlAuditRepository(brain / "99_system" / "audit")
    projection = SQLiteProjection(tmp_path / "data" / "brain.sqlite")
    knowledge, knowledge_base = repository(Knowledge, brain, audit, projection, fixed_time)
    experience, experience_base = repository(Experience, brain, audit, projection, fixed_time)
    sops, sops_base = repository(SOP, brain, audit, projection, fixed_time)
    skills, skills_base = repository(Skill, brain, audit, projection, fixed_time)
    capabilities, capabilities_base = repository(
        Capability, brain, audit, projection, fixed_time
    )
    tasks, tasks_base = repository(Task, brain, audit, projection, fixed_time)
    tools, tools_base = repository(ToolDefinition, brain, audit, projection, fixed_time)
    service = CapabilityService(
        knowledge_repository=knowledge,
        experience_repository=experience,
        sop_repository=sops,
        skill_repository=skills,
        capability_repository=capabilities,
        task_repository=tasks,
        tool_repository=tools,
        package_store=FileSkillPackageStore(brain),
        evaluator_ids={"eval_product_quality"},
        regression_ids={"reg_scope"},
        clock=lambda: fixed_time,
    )
    return service, {
        "knowledge": knowledge_base,
        "experience": experience_base,
        "sop": sops_base,
        "skill": skills_base,
        "capability": capabilities_base,
        "task": tasks_base,
        "tool": tools_base,
    }


def seed_relationships(service, repos, fixed_time):
    common = {
        "created_at": fixed_time,
        "updated_at": fixed_time,
        "provenance": Provenance(actor="user", reason="fixture"),
    }
    knowledge = Knowledge(
        id="knw_0123456789abcdef0123456789abcdef",
        type=KnowledgeType.METHOD,
        title="Scoped audit",
        summary="Audit within scope",
        body="Inspect, verify, and report.",
        sources=["src_0123456789abcdef0123456789abcdef"],
        confidence=0.9,
        status=KnowledgeStatus.VERIFIED,
        **common,
    )
    experience = Experience(
        id="exp_0123456789abcdef0123456789abcdef",
        type=ExperienceType.SUCCESS,
        title="Audit passed",
        context="Real task",
        actual="Report accepted",
        sources=["task_0123456789abcdef0123456789abcdef"],
        status="active",
        **common,
    )
    tool = ToolDefinition(
        id="tool_0123456789abcdef0123456789abcdef",
        name="filesystem",
        description="Scoped filesystem",
        permissions=["read"],
        status=AvailabilityStatus.AVAILABLE,
        **common,
    )
    repos["knowledge"].create(knowledge, actor="user", reason="fixture")
    repos["experience"].create(experience, actor="user", reason="fixture")
    repos["tool"].create(tool, actor="user", reason="fixture")
    sop = service.create_sop(
        name="Product audit SOP",
        purpose="Produce a scoped audit",
        inputs=["repository"],
        steps=["inspect", "verify", "report"],
        outputs=["audit_report"],
        success_criteria=["evidence_backed"],
        actor="user",
    )
    skill = service.create_skill(
        name="product-audit",
        description="Execute the audit SOP",
        sop_ids=[sop.id],
        inputs=["repository"],
        outputs=["audit_report"],
        required_tool_ids=[tool.id],
        skill_markdown="# Product Audit\n\nFollow the linked SOP and tests.",
        actor="user",
    )
    package = service.package_store.package_path(skill)
    test_file = package / "tests" / "test_scope.py"
    test_file.write_text("def test_scope():\n    assert True\n", encoding="utf-8")
    skill = service.mark_skill_tested(
        skill.id, test_paths=["tests/test_scope.py"], actor="user"
    )
    return knowledge, experience, tool, sop, skill


def test_registry_resolves_real_links_and_preserves_honest_zero_metrics(
    tmp_path: Path, fixed_time: datetime
) -> None:
    service, repos = build_registry(tmp_path, fixed_time)
    knowledge, experience, tool, sop, skill = seed_relationships(
        service, repos, fixed_time
    )
    capability = service.register(
        name="Product audit",
        description="Produce an evidence-backed audit",
        inputs=["repository"],
        outputs=["audit_report"],
        knowledge_ids=[knowledge.id],
        experience_ids=[experience.id],
        sop_ids=[sop.id],
        skill_ids=[skill.id],
        required_tool_ids=[tool.id],
        actor="user",
    )

    detail = service.detail(capability.id)

    assert detail.broken_ids == []
    assert detail.relationship_counts == {
        "knowledge": 1,
        "experience": 1,
        "sop": 1,
        "skill": 1,
        "tool": 1,
        "evidence": 0,
    }
    assert detail.capability.metrics.executions == 0
    assert detail.capability.metrics.successes == 0
    assert service.list() == [capability]
    package = tmp_path / "brain" / "05_capabilities" / "skills" / "product-audit"
    assert (package / "SKILL.md").exists()
    assert (package / "skill.yaml").exists()
    for folder in ("examples", "scripts", "tests", "resources", "evals"):
        assert (package / folder).is_dir()


def test_registry_reports_broken_relationships_instead_of_hiding_them(
    tmp_path: Path, fixed_time: datetime
) -> None:
    service, _ = build_registry(tmp_path, fixed_time)
    capability = service.register(
        name="Broken capability",
        description="References missing knowledge",
        inputs=[],
        outputs=[],
        knowledge_ids=["knw_ffffffffffffffffffffffffffffffff"],
        actor="user",
    )

    assert service.detail(capability.id).broken_ids == [
        "knw_ffffffffffffffffffffffffffffffff"
    ]


def test_verified_transition_requires_complete_evidence_and_derives_metrics(
    tmp_path: Path, fixed_time: datetime
) -> None:
    service, repos = build_registry(tmp_path, fixed_time)
    knowledge, experience, tool, sop, skill = seed_relationships(
        service, repos, fixed_time
    )
    incomplete = service.register(
        name="Incomplete",
        description="Knowledge is not capability proof",
        inputs=[],
        outputs=[],
        knowledge_ids=[knowledge.id],
        actor="user",
    )
    with pytest.raises(CapabilityVerificationError):
        service.verify(incomplete.id, actor="user")

    task = Task(
        id="task_0123456789abcdef0123456789abcdef",
        request="Audit product",
        task_type="product_audit",
        goal="Produce report",
        risk_level=RiskLevel.LOW,
        results=[{"artifact": "audit.md"}],
        evaluation={"passed": True, "evidence": ["audit.md"]},
        status=TaskStatus.COMPLETED,
        completed_at=fixed_time,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=Provenance(actor="user", reason="real execution"),
    )
    repos["task"].create(task, actor="user", reason="real evaluated task")
    candidate = service.register(
        name="Verified audit",
        description="Evidence-backed audit capability",
        inputs=["repository"],
        outputs=["audit_report"],
        knowledge_ids=[knowledge.id],
        experience_ids=[experience.id],
        sop_ids=[sop.id],
        skill_ids=[skill.id],
        required_tool_ids=[tool.id],
        evaluator_ids=["eval_product_quality"],
        regression_ids=["reg_scope"],
        evidence=[task.id],
        actor="user",
    )

    verified = service.verify(candidate.id, actor="user")

    assert verified.status is CapabilityStatus.VERIFIED
    assert verified.maturity is CapabilityMaturity.L4
    assert verified.metrics.executions == 1
    assert verified.metrics.successes == 1
    assert verified.last_verified == fixed_time
