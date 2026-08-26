from collections.abc import Callable
from datetime import datetime

from pydantic import Field

from core.domain.capability import (
    Capability,
    CapabilityMaturity,
    CapabilityStatus,
    ExecutionMetrics,
    Skill,
    SkillStatus,
    SOP,
)
from core.domain.common import Provenance, StrictModel, utc_now
from core.domain.ids import new_id
from core.domain.project import TaskStatus
from core.ports.capabilities import SkillPackageStore
from core.ports.repositories import (
    CapabilityRepository,
    ExperienceRepository,
    KnowledgeRepository,
    SkillRepository,
    SOPRepository,
    TaskRepository,
    ToolRepository,
)


class CapabilityVerificationError(ValueError):
    pass


class CapabilityDetail(StrictModel):
    capability: Capability
    broken_ids: list[str] = Field(default_factory=list)
    relationship_counts: dict[str, int]


class CapabilityService:
    def __init__(
        self,
        *,
        knowledge_repository: KnowledgeRepository,
        experience_repository: ExperienceRepository,
        sop_repository: SOPRepository,
        skill_repository: SkillRepository,
        capability_repository: CapabilityRepository,
        task_repository: TaskRepository,
        tool_repository: ToolRepository,
        package_store: SkillPackageStore,
        evaluator_ids: set[str],
        regression_ids: set[str],
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.knowledge_repository = knowledge_repository
        self.experience_repository = experience_repository
        self.sop_repository = sop_repository
        self.skill_repository = skill_repository
        self.capability_repository = capability_repository
        self.task_repository = task_repository
        self.tool_repository = tool_repository
        self.package_store = package_store
        self.evaluator_ids = evaluator_ids
        self.regression_ids = regression_ids
        self.clock = clock

    def create_sop(
        self,
        *,
        name: str,
        purpose: str,
        inputs: list[str],
        steps: list[str],
        outputs: list[str],
        success_criteria: list[str],
        actor: str,
    ) -> SOP:
        now = self.clock()
        sop = SOP(
            id=new_id("sop"),
            name=name,
            purpose=purpose,
            inputs=inputs,
            steps=steps,
            outputs=outputs,
            success_criteria=success_criteria,
            status="active",
            created_at=now,
            updated_at=now,
            provenance=Provenance(actor=actor, reason=f"approve SOP: {name}"),
        )
        return self.sop_repository.create(sop, actor=actor, reason="create approved SOP")

    def create_skill(
        self,
        *,
        name: str,
        description: str,
        sop_ids: list[str],
        inputs: list[str],
        outputs: list[str],
        required_tool_ids: list[str],
        skill_markdown: str,
        actor: str,
    ) -> Skill:
        now = self.clock()
        skill = Skill(
            id=new_id("skill"),
            name=name,
            description=description,
            package_path=f"brain/05_capabilities/skills/{name}",
            sop_ids=sop_ids,
            inputs=inputs,
            outputs=outputs,
            required_tool_ids=required_tool_ids,
            status=SkillStatus.DRAFT,
            created_at=now,
            updated_at=now,
            provenance=Provenance(actor=actor, source_ids=sop_ids, reason="create Skill package"),
        )
        self.package_store.initialize(skill, skill_markdown)
        return self.skill_repository.create(skill, actor=actor, reason="register draft Skill")

    def mark_skill_tested(
        self, skill_id: str, *, test_paths: list[str], actor: str
    ) -> Skill:
        skill = self.skill_repository.get(skill_id)
        if not self.package_store.test_paths_exist(skill, test_paths):
            raise ValueError("Skill tests must exist inside the package")
        data = skill.model_dump(mode="python")
        data.update(
            {
                "version": skill.version + 1,
                "updated_at": self.clock(),
                "test_paths": test_paths,
                "status": SkillStatus.TESTED,
                "provenance": Provenance(actor=actor, source_ids=skill.sop_ids, reason="Skill tests exist"),
            }
        )
        return self.skill_repository.update(
            Skill.model_validate(data), actor=actor, reason="mark Skill tested"
        )

    def register(self, *, actor: str, **fields) -> Capability:
        now = self.clock()
        capability = Capability(
            id=new_id("cap"),
            status=CapabilityStatus.CANDIDATE,
            maturity=CapabilityMaturity.L0,
            created_at=now,
            updated_at=now,
            provenance=Provenance(actor=actor, reason="register Capability candidate"),
            **fields,
        )
        return self.capability_repository.create(
            capability, actor=actor, reason="register Capability candidate"
        )

    def list(self) -> list[Capability]:
        return self.capability_repository.list()

    def detail(self, capability_id: str) -> CapabilityDetail:
        capability = self.capability_repository.get(capability_id)
        groups = {
            "knowledge": (capability.knowledge_ids, self.knowledge_repository),
            "experience": (capability.experience_ids, self.experience_repository),
            "sop": (capability.sop_ids, self.sop_repository),
            "skill": (capability.skill_ids, self.skill_repository),
            "tool": (capability.required_tool_ids, self.tool_repository),
            "evidence": (capability.evidence, self.task_repository),
        }
        broken: list[str] = []
        counts: dict[str, int] = {}
        for name, (identifiers, repository) in groups.items():
            resolved = 0
            for identifier in identifiers:
                try:
                    repository.get(identifier)
                except Exception:
                    broken.append(identifier)
                else:
                    resolved += 1
            counts[name] = resolved
        return CapabilityDetail(
            capability=capability,
            broken_ids=sorted(set(broken)),
            relationship_counts=counts,
        )

    def verify(self, capability_id: str, *, actor: str) -> Capability:
        capability = self.capability_repository.get(capability_id)
        detail = self.detail(capability_id)
        failures: list[str] = []
        if detail.broken_ids:
            failures.append("broken relationships")
        if not capability.evidence:
            failures.append("real evaluated Task evidence")
        if not capability.sop_ids or any(
            self.sop_repository.get(identifier).status != "active"
            for identifier in capability.sop_ids
        ):
            failures.append("active SOP")
        if not capability.skill_ids or any(
            self.skill_repository.get(identifier).status
            not in {SkillStatus.TESTED, SkillStatus.ACTIVE}
            for identifier in capability.skill_ids
        ):
            failures.append("tested Skill")
        if not capability.evaluator_ids or not set(capability.evaluator_ids) <= self.evaluator_ids:
            failures.append("registered evaluator")
        if not capability.regression_ids or not set(capability.regression_ids) <= self.regression_ids:
            failures.append("registered regression")
        tasks = [self.task_repository.get(identifier) for identifier in capability.evidence]
        evaluated = [
            task
            for task in tasks
            if task.status is TaskStatus.COMPLETED and bool(task.evaluation)
        ]
        successes = sum(task.evaluation.get("passed") is True for task in evaluated)
        if not evaluated or successes == 0:
            failures.append("passing evaluated Task")
        if failures:
            raise CapabilityVerificationError(
                "Capability verification blocked: " + ", ".join(failures)
            )
        now = self.clock()
        data = capability.model_dump(mode="python")
        data.update(
            {
                "version": capability.version + 1,
                "updated_at": now,
                "status": CapabilityStatus.VERIFIED,
                "maturity": CapabilityMaturity.L4,
                "metrics": ExecutionMetrics(executions=len(evaluated), successes=successes),
                "last_verified": now,
                "provenance": Provenance(actor=actor, source_ids=capability.evidence, reason="evidence gates passed"),
            }
        )
        return self.capability_repository.update(
            Capability.model_validate(data), actor=actor, reason="verify Capability from real evidence"
        )
