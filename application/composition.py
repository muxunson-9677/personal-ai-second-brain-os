from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel

from adapters.agents.manual import ManualHandoffAdapter
from adapters.index.projected_repository import ProjectedRepository
from adapters.index.sqlite import SQLiteProjection
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.capability_packages import FileSkillPackageStore
from adapters.storage.layout import CanonicalLayout
from adapters.storage.raw import FileRawStore
from adapters.storage.repositories import YamlFileRepository
from adapters.storage.staging import FileStagingStore
from core.domain.capability import Capability, PreventionRule, RuleSeverity, Skill, SOP
from core.domain.curation import CuratorDecision
from core.domain.experience import Decision, Experience
from core.domain.knowledge import Knowledge
from core.domain.project import Project, RiskLevel, Task
from core.domain.runtime import ContextPack, Job, ToolDefinition
from core.domain.source import Source
from core.services.capabilities import CapabilityService
from core.services.curation import CurationService
from core.services.feedback import DecisionService, FeedbackService
from core.services.ingestion import IngestionService
from core.services.projects import ProjectService
from core.services.runtime import ContextCompiler, TaskRuntime
from parsers.pdf import PDFParser
from parsers.registry import ParserRegistry
from parsers.text import MarkdownParser, TextParser


def _json(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_json(item) for item in value]
    if isinstance(value, dict):
        return {key: _json(item) for key, item in value.items()}
    return value


class BrainApplication:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.brain_root = self.root / "brain"
        self.layout = CanonicalLayout(self.brain_root)
        self.audit_repository = JsonlAuditRepository(
            self.brain_root / "99_system" / "audit"
        )
        self.projection = SQLiteProjection(self.root / "data" / "brain.sqlite")

        def repository(model):
            canonical = YamlFileRepository(model, self.layout, self.audit_repository)
            return ProjectedRepository(canonical, self.projection)

        self.repositories = {
            "source": repository(Source),
            "knowledge": repository(Knowledge),
            "experience": repository(Experience),
            "decision": repository(Decision),
            "rule": repository(PreventionRule),
            "sop": repository(SOP),
            "skill": repository(Skill),
            "capability": repository(Capability),
            "project": repository(Project),
            "task": repository(Task),
            "context": repository(ContextPack),
            "job": repository(Job),
            "tool": repository(ToolDefinition),
        }
        canonical_items = [
            item
            for repository_instance in self.repositories.values()
            for item in repository_instance.list()
        ]
        if self.projection.check_consistency(canonical_items):
            self.projection.rebuild(canonical_items)

        self.staging_store = FileStagingStore(self.brain_root)
        self.ingestion_service = IngestionService(
            source_repository=self.repositories["source"],
            job_repository=self.repositories["job"],
            raw_store=FileRawStore(self.brain_root),
            staging_store=self.staging_store,
            parser_registry=ParserRegistry([MarkdownParser(), TextParser(), PDFParser()]),
        )
        self.curation_service = CurationService(
            knowledge_repository=self.repositories["knowledge"],
            staging_store=self.staging_store,
        )
        self.project_service = ProjectService(
            project_repository=self.repositories["project"],
            task_repository=self.repositories["task"],
            decision_repository=self.repositories["decision"],
            experience_repository=self.repositories["experience"],
        )
        self.task_runtime = TaskRuntime(
            task_repository=self.repositories["task"],
            project_repository=self.repositories["project"],
        )
        self.context_compiler = ContextCompiler(
            project_repository=self.repositories["project"],
            task_repository=self.repositories["task"],
            decision_repository=self.repositories["decision"],
            experience_repository=self.repositories["experience"],
            rule_repository=self.repositories["rule"],
            knowledge_repository=self.repositories["knowledge"],
            capability_repository=self.repositories["capability"],
            context_repository=self.repositories["context"],
            index=self.projection,
        )
        self.feedback_service = FeedbackService(
            experience_repository=self.repositories["experience"],
            rule_repository=self.repositories["rule"],
        )
        self.decision_service = DecisionService(
            decision_repository=self.repositories["decision"]
        )
        self.capability_service = CapabilityService(
            knowledge_repository=self.repositories["knowledge"],
            experience_repository=self.repositories["experience"],
            sop_repository=self.repositories["sop"],
            skill_repository=self.repositories["skill"],
            capability_repository=self.repositories["capability"],
            task_repository=self.repositories["task"],
            tool_repository=self.repositories["tool"],
            package_store=FileSkillPackageStore(self.brain_root),
            evaluator_ids=set(),
            regression_ids=set(),
        )
        self.handoff_adapter = ManualHandoffAdapter(
            self.brain_root / "09_outputs"
        )

    def ingest(self, location: str, *, kind: str, promote: bool = False) -> dict[str, Any]:
        if kind == "file":
            result = self.ingestion_service.ingest_file(Path(location))
        elif kind == "folder":
            result = self.ingestion_service.ingest_folder(Path(location))
        elif kind == "repository":
            result = self.ingestion_service.ingest_repository(Path(location))
        elif kind == "url":
            result = self.ingestion_service.ingest_url(location)
        else:
            raise ValueError(f"unsupported ingestion kind: {kind}")
        output = _json(result)
        output["curation"] = []
        if promote:
            for candidate_id in result.candidate_ids:
                outcome = self.curation_service.apply(
                    candidate_id,
                    CuratorDecision.PROMOTE,
                    actor="user",
                    reason="explicit promote requested at ingestion",
                )
                output["curation"].append(_json(outcome))
        return output

    def curate(
        self,
        candidate_id: str,
        *,
        decision: CuratorDecision,
        target_id: str | None,
        reason: str,
        conflict: bool = False,
    ) -> dict[str, Any]:
        return _json(
            self.curation_service.apply(
                candidate_id,
                decision,
                actor="user",
                reason=reason,
                target_id=target_id,
                conflict=conflict,
            )
        )

    def search(self, query: str, *, limit: int = 20) -> list[dict[str, Any]]:
        return _json(self.projection.search(query, limit=limit))

    def ask(self, query: str, *, limit: int = 8) -> dict[str, Any]:
        results = self.search(query, limit=limit)
        return {
            "status": "available",
            "answer": (
                f"Local canonical search found {len(results)} matching object(s)."
                if results
                else "No matching canonical knowledge was found."
            ),
            "results": results,
            "synthesis_provider": "not_configured",
        }

    def create_project(self, **fields) -> Project:
        return self.project_service.create(**fields)

    def list_projects(self) -> list[dict[str, Any]]:
        return _json(self.repositories["project"].list())

    def continue_project(self, identifier: str) -> dict[str, Any]:
        return _json(self.project_service.resume(identifier))

    def create_task(
        self,
        *,
        request: str,
        project_id: str | None,
        goal: str,
        constraints: list[str],
        risk_level: RiskLevel,
        task_type: str | None,
        acceptance_criteria: list[str],
        permissions: list[str],
        prohibited_actions: list[str],
        required_capability_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        task = self.task_runtime.create_task(
            request=request,
            project_id=project_id,
            task_type=task_type,
            goal=goal,
            constraints=constraints,
            risk_level=risk_level,
            required_capability_ids=required_capability_ids,
            actor="user",
        )
        context = self.context_compiler.compile(
            task.id,
            actor="runtime",
            acceptance_criteria=acceptance_criteria,
            permissions=permissions,
            prohibited_actions=prohibited_actions,
        )
        package = self.context_compiler.execution_package(task.id, context.id)
        path = self.handoff_adapter.export(package)
        return {
            "task": _json(self.repositories["task"].get(task.id)),
            "context": _json(context),
            "handoff": {**_json(package), "path": str(path)},
        }

    def get_task(self, task_id: str) -> dict[str, Any]:
        task = self.repositories["task"].get(task_id)
        context = (
            self.repositories["context"].get(task.context_pack_id)
            if task.context_pack_id
            else None
        )
        return {"task": _json(task), "context": _json(context)}

    def feedback(self, *, kind: str, **fields) -> dict[str, Any]:
        if kind == "success":
            return _json(self.feedback_service.record_success(actor="user", **fields))
        if kind == "error":
            severity = fields.pop("severity")
            fields["severity"] = (
                severity if isinstance(severity, RuleSeverity) else RuleSeverity(severity)
            )
            return _json(self.feedback_service.record_error(actor="user", **fields))
        raise ValueError("feedback kind must be success or error")

    def capabilities(self) -> list[dict[str, Any]]:
        return _json(
            [
                self.capability_service.detail(item.id)
                for item in self.capability_service.list()
            ]
        )

    def health(self) -> dict[str, Any]:
        return {
            "status": "pending",
            "detail": "Full Brain Health checks are scheduled for M10.",
            "checks": [],
        }

    def audit(self) -> list[dict[str, Any]]:
        return _json(self.audit_repository.query())

    def inbox(self) -> list[dict[str, Any]]:
        return _json(self.staging_store.list())

    def knowledge(self) -> list[dict[str, Any]]:
        return _json(self.repositories["knowledge"].list())

    def experiences(self) -> list[dict[str, Any]]:
        return _json(self.repositories["experience"].list())

    @staticmethod
    def settings() -> dict[str, str]:
        return {
            "model_provider": "not_configured",
            "agent_execution": "manual_handoff",
            "obsidian": "optional",
            "canonical_storage": "files",
            "search_projection": "sqlite_fts5",
        }


def build_application(root: Path) -> BrainApplication:
    return BrainApplication(root)
