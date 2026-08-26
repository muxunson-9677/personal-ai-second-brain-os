from collections.abc import Callable
from datetime import datetime

from core.domain.capability import PreventionRule, RuleSeverity, RuleTrigger
from core.domain.common import Provenance, StrictModel, utc_now
from core.domain.experience import (
    Decision,
    DecisionStatus,
    Experience,
    ExperienceType,
    Impact,
    VerificationRecord,
)
from core.domain.ids import ExperienceId, RuleId, new_id
from core.ports.repositories import (
    DecisionRepository,
    ExperienceRepository,
    RuleRepository,
)


class ErrorFeedbackResult(StrictModel):
    experience_id: ExperienceId
    rule_id: RuleId


class FeedbackService:
    def __init__(
        self,
        *,
        experience_repository: ExperienceRepository,
        rule_repository: RuleRepository,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.experience_repository = experience_repository
        self.rule_repository = rule_repository
        self.clock = clock

    def record_error(
        self,
        *,
        title: str,
        project_id: str,
        task_id: str,
        context: str,
        expected: str,
        actual: str,
        root_causes: list[str],
        resolution: str,
        lesson: str,
        rule_name: str,
        rule_text: str,
        task_types: list[str],
        keywords: list[str],
        severity: RuleSeverity,
        actor: str,
    ) -> ErrorFeedbackResult:
        now = self.clock()
        experience = Experience(
            id=new_id("exp"),
            type=ExperienceType.ERROR,
            title=title,
            project_id=project_id,
            task_id=task_id,
            context=context,
            expected=expected,
            actual=actual,
            impact=Impact.MEDIUM,
            root_causes=root_causes,
            resolution=resolution,
            verification=VerificationRecord(status="unverified", evidence=[]),
            lessons=[lesson],
            sources=[task_id],
            status="active",
            created_at=now,
            updated_at=now,
            provenance=Provenance(actor=actor, source_ids=[task_id], reason=title),
        )
        experience = self.experience_repository.create(
            experience, actor=actor, reason="record explicit error feedback"
        )
        rule = PreventionRule(
            id=new_id("rule"),
            name=rule_name,
            trigger=RuleTrigger(task_types=task_types, keywords=keywords),
            rule=rule_text,
            severity=severity,
            origin_experience_id=experience.id,
            verification_method="context_inclusion_and_task_evaluation",
            status="active",
            created_at=now,
            updated_at=now,
            provenance=Provenance(
                actor=actor, source_ids=[experience.id], reason=lesson
            ),
        )
        rule = self.rule_repository.create(
            rule, actor=actor, reason="derive prevention Rule from explicit error"
        )
        data = experience.model_dump(mode="python")
        data.update(
            {
                "version": experience.version + 1,
                "updated_at": now,
                "prevention_rule_ids": [rule.id],
                "provenance": Provenance(
                    actor=actor,
                    source_ids=[task_id, rule.id],
                    reason="link derived prevention Rule",
                ),
            }
        )
        self.experience_repository.update(
            Experience.model_validate(data),
            actor=actor,
            reason="link prevention Rule to Experience",
        )
        return ErrorFeedbackResult(experience_id=experience.id, rule_id=rule.id)

    def record_success(
        self,
        *,
        title: str,
        project_id: str,
        task_id: str,
        context: str,
        actual: str,
        lesson: str,
        evidence: list[str],
        verification_status: str,
        actor: str,
    ) -> Experience:
        now = self.clock()
        success = Experience(
            id=new_id("exp"),
            type=ExperienceType.SUCCESS,
            title=title,
            project_id=project_id,
            task_id=task_id,
            context=context,
            actual=actual,
            impact=Impact.LOW,
            verification=VerificationRecord(
                status=verification_status, evidence=evidence
            ),
            lessons=[lesson],
            sources=[task_id],
            status="active",
            created_at=now,
            updated_at=now,
            provenance=Provenance(actor=actor, source_ids=[task_id], reason=title),
        )
        return self.experience_repository.create(
            success, actor=actor, reason="record explicit success feedback"
        )


class DecisionService:
    def __init__(
        self,
        *,
        decision_repository: DecisionRepository,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.decision_repository = decision_repository
        self.clock = clock

    def create(
        self,
        *,
        project_id: str,
        question: str,
        decision: str,
        reasons: list[str],
        actor: str,
        alternatives: list[str] | None = None,
    ) -> Decision:
        now = self.clock()
        item = Decision(
            id=new_id("dec"),
            project_id=project_id,
            question=question,
            decision=decision,
            reasons=reasons,
            alternatives=alternatives or [],
            status=DecisionStatus.ACTIVE,
            created_at=now,
            updated_at=now,
            provenance=Provenance(actor=actor, reason=question),
        )
        return self.decision_repository.create(
            item, actor=actor, reason="record project Decision"
        )

    def supersede(
        self,
        decision_id: str,
        *,
        decision: str,
        reasons: list[str],
        actor: str,
    ) -> Decision:
        previous = self.decision_repository.get(decision_id)
        replacement = self.create(
            project_id=previous.project_id,
            question=previous.question,
            decision=decision,
            reasons=reasons,
            actor=actor,
            alternatives=[previous.decision, *previous.alternatives],
        )
        data = previous.model_dump(mode="python")
        data.update(
            {
                "version": previous.version + 1,
                "updated_at": self.clock(),
                "status": DecisionStatus.SUPERSEDED,
                "superseded_by": replacement.id,
                "provenance": Provenance(
                    actor=actor,
                    source_ids=[replacement.id],
                    reason="superseded by a new active Decision",
                ),
            }
        )
        self.decision_repository.update(
            Decision.model_validate(data),
            actor=actor,
            reason="supersede prior Decision",
        )
        return replacement
