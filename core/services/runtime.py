from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timedelta

from core.domain.capability import Capability, PreventionRule, RuleSeverity
from core.domain.common import DomainObject, Provenance, utc_now
from core.domain.experience import Decision, DecisionStatus, Experience, ExperienceType
from core.domain.ids import new_id
from core.domain.knowledge import Knowledge, KnowledgeStatus
from core.domain.project import Project, RiskLevel, Task, TaskStatus
from core.domain.runtime import (
    ContextPack,
    ContextSelection,
    ExecutionContextItem,
    ExecutionPackage,
)
from core.ports.index import IndexProjection
from core.ports.repositories import (
    CapabilityRepository,
    ContextPackRepository,
    DecisionRepository,
    ExperienceRepository,
    KnowledgeRepository,
    ProjectRepository,
    RuleRepository,
    TaskRepository,
)


class ContextBudgetError(ValueError):
    pass


def _unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(values))


class TaskRuntime:
    def __init__(
        self,
        *,
        task_repository: TaskRepository,
        project_repository: ProjectRepository,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.task_repository = task_repository
        self.project_repository = project_repository
        self.clock = clock

    @staticmethod
    def classify(request: str) -> str:
        text = request.casefold()
        patterns = (
            ("error_feedback", ("error", "failed", "failure", "报错", "失败")),
            ("positive_feedback", ("success", "worked", "成功", "有效")),
            ("project_resume", ("resume", "continue", "恢复", "继续项目")),
            ("ingestion", ("ingest", "import", "导入", "摄取")),
            ("capability_query", ("capability", "能力")),
            ("health", ("health", "健康", "诊断")),
            ("search", ("search", "find", "搜索", "查找")),
        )
        return next(
            (kind for kind, terms in patterns if any(term in text for term in terms)),
            "general_task",
        )

    def create_task(
        self,
        *,
        request: str,
        project_id: str | None,
        goal: str,
        constraints: list[str],
        risk_level: RiskLevel,
        actor: str,
        task_type: str | None = None,
        required_capability_ids: list[str] | None = None,
    ) -> Task:
        now = self.clock()
        if project_id is not None:
            self.project_repository.get(project_id)
        task = Task(
            id=new_id("task"),
            request=request,
            project_id=project_id,
            task_type=task_type or self.classify(request),
            goal=goal,
            constraints=constraints,
            risk_level=risk_level,
            required_capability_ids=required_capability_ids or [],
            status=TaskStatus.PENDING,
            created_at=now,
            updated_at=now,
            provenance=Provenance(
                actor=actor,
                source_ids=[project_id] if project_id else [],
                reason="create Task",
            ),
        )
        persisted = self.task_repository.create(
            task, actor=actor, reason="create runtime Task"
        )
        if project_id is not None:
            project = self.project_repository.get(project_id)
            data = project.model_dump(mode="python")
            data.update(
                version=project.version + 1,
                updated_at=now,
                pending_task_ids=_unique([*project.pending_task_ids, task.id]),
                provenance=Provenance(
                    actor=actor,
                    source_ids=[task.id],
                    reason="register pending Task",
                ),
            )
            self.project_repository.update(
                Project.model_validate(data),
                actor=actor,
                reason="register pending Task",
            )
        return persisted


class ContextCompiler:
    POLICY_VERSION = "v1"

    def __init__(
        self,
        *,
        project_repository: ProjectRepository,
        task_repository: TaskRepository,
        decision_repository: DecisionRepository,
        experience_repository: ExperienceRepository,
        rule_repository: RuleRepository,
        knowledge_repository: KnowledgeRepository,
        capability_repository: CapabilityRepository,
        context_repository: ContextPackRepository,
        index: IndexProjection,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.project_repository = project_repository
        self.task_repository = task_repository
        self.decision_repository = decision_repository
        self.experience_repository = experience_repository
        self.rule_repository = rule_repository
        self.knowledge_repository = knowledge_repository
        self.capability_repository = capability_repository
        self.context_repository = context_repository
        self.index = index
        self.clock = clock

    def compile(
        self,
        task_id: str,
        *,
        actor: str,
        size_budget: int = 20,
        acceptance_criteria: list[str] | None = None,
        permissions: list[str] | None = None,
        prohibited_actions: list[str] | None = None,
    ) -> ContextPack:
        if size_budget < 1:
            raise ContextBudgetError("size budget must be positive")
        task = self.task_repository.get(task_id)
        project = (
            self.project_repository.get(task.project_id) if task.project_id else None
        )
        selections: list[ContextSelection] = []
        decisions: list[Decision] = []
        rules: list[PreventionRule] = []
        experiences: list[Experience] = []
        capabilities: list[Capability] = []

        if project is not None:
            decisions = [
                decision
                for decision in (
                    self.decision_repository.get(identifier)
                    for identifier in project.decision_ids
                )
                if decision.status is DecisionStatus.ACTIVE
            ]
            selections.extend(
                self._selection(
                    decision, 100, ["project_match", "active_project_decision"]
                )
                for decision in decisions
            )

        matched_rule_origins: dict[str, Experience] = {}
        rule_candidates = self.rule_repository.list()[:200]
        for rule in rule_candidates:
            match = self._match_rule(rule, task, project)
            if match is None:
                continue
            score, reasons, origin = match
            rules.append(rule)
            selections.append(self._selection(rule, score, reasons))
            if origin.id not in matched_rule_origins:
                matched_rule_origins[origin.id] = origin
                experiences.append(origin)
                selections.append(
                    self._selection(
                        origin,
                        min(score, 99),
                        ["project_match", "origin_of_selected_rule", "error_experience"],
                    )
                )

        for identifier in task.required_capability_ids:
            capability = self.capability_repository.get(identifier)
            capabilities.append(capability)
            selections.append(
                self._selection(capability, 95, ["required_capability"])
            )

        if len(selections) > size_budget:
            raise ContextBudgetError(
                f"{len(selections)} mandatory items exceed size budget {size_budget}"
            )

        knowledge_candidates = self._knowledge_candidates(task)
        remaining = size_budget - len(selections)
        chosen_knowledge = knowledge_candidates[:remaining]
        selections.extend(item[1] for item in chosen_knowledge)
        knowledge = [item[0] for item in chosen_knowledge]
        now = self.clock()
        context = ContextPack(
            id=new_id("ctx"),
            task_id=task.id,
            project_id=task.project_id,
            task_goal=task.goal,
            task_request=task.request,
            project_current_state=project.current_state if project else "",
            constraints=_unique([*(project.constraints if project else []), *task.constraints]),
            locked_items=list(project.locked_items if project else []),
            relevant_knowledge_ids=[item.id for item in knowledge],
            relevant_experience_ids=[item.id for item in experiences],
            relevant_error_ids=[
                item.id
                for item in experiences
                if item.type in {ExperienceType.ERROR, ExperienceType.FAILURE, ExperienceType.INCIDENT}
            ],
            relevant_decision_ids=[item.id for item in decisions],
            capability_ids=[item.id for item in capabilities],
            skill_ids=_unique(
                [skill_id for item in capabilities for skill_id in item.skill_ids]
            ),
            relevant_rule_ids=[item.id for item in rules],
            regression_ids=_unique(
                [regression for item in capabilities for regression in item.regression_ids]
            ),
            selections=selections,
            acceptance_criteria=acceptance_criteria or [],
            permissions=permissions or [],
            prohibited_actions=_unique(
                [
                    *(prohibited_actions or []),
                    *(f"LOCK: {item}" for item in (project.locked_items if project else [])),
                    *(rule.rule for rule in rules),
                ]
            ),
            policy_version=self.POLICY_VERSION,
            size_budget=size_budget,
            excluded_counts={
                "knowledge": len(knowledge_candidates) - len(knowledge),
                "rules": len(rule_candidates) - len(rules),
            },
            status="compiled",
            created_at=now,
            updated_at=now,
            provenance=Provenance(
                actor=actor,
                source_ids=[task.id, *(item.object_id for item in selections)],
                reason="compile bounded relevant context",
            ),
        )
        persisted = self.context_repository.create(
            context, actor=actor, reason="compile Context Pack"
        )
        task_data = task.model_dump(mode="python")
        task_data.update(
            version=task.version + 1,
            updated_at=now,
            context_pack_id=persisted.id,
            provenance=Provenance(
                actor=actor,
                source_ids=[persisted.id],
                reason="attach Context Pack",
            ),
        )
        self.task_repository.update(
            Task.model_validate(task_data),
            actor=actor,
            reason="attach Context Pack",
        )
        return persisted

    def execution_package(self, task_id: str, context_id: str) -> ExecutionPackage:
        task = self.task_repository.get(task_id)
        context = self.context_repository.get(context_id)
        if context.task_id != task.id:
            raise ValueError("Context Pack belongs to a different Task")
        project = (
            self.project_repository.get(task.project_id) if task.project_id else None
        )
        items = [self._execution_item(selection) for selection in context.selections]
        return ExecutionPackage(
            task_id=task.id,
            context_pack_id=context.id,
            project_id=task.project_id,
            request=task.request,
            goal=task.goal,
            task_type=task.task_type,
            project_current_state=context.project_current_state,
            next_recommended_action=project.next_recommended_action if project else "",
            constraints=context.constraints,
            locked_items=context.locked_items,
            acceptance_criteria=context.acceptance_criteria,
            permissions=context.permissions,
            prohibited_actions=context.prohibited_actions,
            context_items=items,
            execution_plan=task.execution_plan,
            result_contract=[
                "Report changed artifacts and evidence",
                "Report verification outcomes without fabricated success",
                "Return errors or partial state explicitly",
            ],
        )

    def _match_rule(
        self, rule: PreventionRule, task: Task, project: Project | None
    ) -> tuple[float, list[str], Experience] | None:
        if rule.status != "active":
            return None
        text = " ".join([task.request, task.goal, *task.constraints]).casefold()
        task_type_match = any(
            task.task_type.casefold() == item.casefold()
            for item in rule.trigger.task_types
        )
        keyword_match = any(
            keyword.casefold() in text for keyword in rule.trigger.keywords
        )
        if rule.trigger.task_types and not task_type_match:
            return None
        if rule.trigger.keywords and not keyword_match:
            return None
        origin = self.experience_repository.get(rule.origin_experience_id)
        project_match = bool(project and origin.project_id == project.id)
        reasons = []
        score = 0.0
        if project_match:
            reasons.append("project_match")
            score += 30
        if task_type_match:
            reasons.append("task_type_match")
            score += 20
        if keyword_match:
            reasons.append("keyword_match")
            score += 20
        if not rule.trigger.task_types and not rule.trigger.keywords:
            reasons.append("global_trigger")
            score += 10
        if rule.severity is RuleSeverity.VETO:
            reasons.append("veto_rule")
            score += 10
        elif rule.severity is RuleSeverity.REQUIRED:
            reasons.append("required_rule")
            score += 5
        if rule.importance:
            reasons.append("importance")
            score += rule.importance
        recency = self._recency(rule.updated_at)
        if recency:
            reasons.append("recency")
            score += recency
        return min(score, 100), reasons, origin

    def _knowledge_candidates(
        self, task: Task
    ) -> list[tuple[Knowledge, ContextSelection]]:
        terms = _unique(
            re.findall(
                r"[\w-]{2,}",
                " ".join([task.request, task.goal, task.task_type, *task.constraints]).casefold(),
            )
        )[:8]
        hit_ids: set[str] = set()
        for term in terms:
            for hit in self.index.search(
                term, limit=100, object_types={"knowledge"}
            ):
                hit_ids.add(hit.object_id)
        candidates: list[tuple[Knowledge, ContextSelection]] = []
        for identifier in hit_ids:
            item = self.knowledge_repository.get(identifier)
            if item.status in {KnowledgeStatus.DEPRECATED, KnowledgeStatus.ARCHIVED}:
                continue
            reasons = ["full_text_match"]
            score = 20.0 + item.importance
            task_metadata = set(re.split(r"[_\W]+", task.task_type.casefold()))
            item_metadata = {value.casefold() for value in [*item.domains, *item.keywords]}
            if task_metadata & item_metadata:
                reasons.append("metadata_match")
                score += 10
            if item.importance:
                reasons.append("importance")
            recency = self._recency(item.updated_at)
            if recency:
                reasons.append("recency")
                score += recency
            candidates.append((item, self._selection(item, min(score, 100), reasons)))
        return sorted(candidates, key=lambda pair: (-pair[1].score, pair[0].id))

    def _execution_item(self, selection: ContextSelection) -> ExecutionContextItem:
        prefix = selection.object_id.split("_", 1)[0]
        repositories = {
            "dec": self.decision_repository,
            "exp": self.experience_repository,
            "rule": self.rule_repository,
            "knw": self.knowledge_repository,
            "cap": self.capability_repository,
        }
        item = repositories[prefix].get(selection.object_id)
        if isinstance(item, Decision):
            title, content, kind = item.question, item.decision, "decision"
        elif isinstance(item, Experience):
            title, content, kind = item.title, "\n".join([item.context, *item.lessons]), "experience"
        elif isinstance(item, PreventionRule):
            title, content, kind = item.name, item.rule, "rule"
        elif isinstance(item, Knowledge):
            title, content, kind = item.title, item.body, "knowledge"
        else:
            title, content, kind = item.name, item.description, "capability"
        return ExecutionContextItem(
            object_id=item.id,
            object_version=item.version,
            kind=kind,
            title=title,
            content=content,
            reasons=selection.reasons,
        )

    @staticmethod
    def _selection(
        item: DomainObject, score: float, reasons: list[str]
    ) -> ContextSelection:
        return ContextSelection(
            object_id=item.id,
            object_version=item.version,
            score=score,
            reasons=reasons,
        )

    def _recency(self, updated_at: datetime) -> int:
        age = self.clock() - updated_at
        if age <= timedelta(days=30):
            return 10
        if age <= timedelta(days=180):
            return 5
        return 0
