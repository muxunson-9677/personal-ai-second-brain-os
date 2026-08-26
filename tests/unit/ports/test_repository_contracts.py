from typing import get_type_hints

from core.ports.repositories import (
    AuditRepository,
    CapabilityRepository,
    ContextPackRepository,
    DecisionRepository,
    ExperienceRepository,
    JobRepository,
    KnowledgeRepository,
    ProjectRepository,
    Repository,
    RuleRepository,
    SkillRepository,
    SOPRepository,
    SourceRepository,
    TaskRepository,
)


def test_generic_repository_exposes_versioned_canonical_operations() -> None:
    operations = {"create", "get", "list", "update", "history", "restore"}

    assert operations <= set(Repository.__dict__)


def test_named_repository_ports_share_the_canonical_contract() -> None:
    ports = [
        SourceRepository,
        KnowledgeRepository,
        ExperienceRepository,
        DecisionRepository,
        RuleRepository,
        SOPRepository,
        SkillRepository,
        CapabilityRepository,
        ProjectRepository,
        TaskRepository,
        ContextPackRepository,
        JobRepository,
    ]

    for port in ports:
        assert issubclass(port, Repository)


def test_audit_repository_is_append_only_and_queryable() -> None:
    assert {"append", "query"} <= set(AuditRepository.__dict__)
    hints = get_type_hints(AuditRepository.append)

    assert hints["return"] is type(None)
