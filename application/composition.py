from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, TypeVar
from uuid import uuid4

from pydantic import BaseModel
from sqlalchemy.exc import DatabaseError

from adapters.agents.manual import ManualHandoffAdapter
from adapters.index.recovery import open_recovering_projection, recover_projection
from adapters.index.projected_repository import ProjectedRepository
from adapters.operations.health import FileHealthProbe
from adapters.operations.logging import JsonlOperationalLogger, NullOperationalLogger
from adapters.storage.audit import JsonlAuditRepository
from adapters.storage.capability_packages import FileSkillPackageStore
from adapters.storage.layout import CanonicalLayout
from adapters.storage.locking import canonical_lock
from adapters.storage.raw import FileRawStore
from adapters.storage.reflection import FileReflectionStore
from adapters.storage.repositories import YamlFileRepository
from adapters.storage.staging import FileStagingStore
from core.domain.capability import Capability, PreventionRule, RuleSeverity, Skill, SOP
from core.domain.curation import CuratorDecision
from core.domain.experience import Decision, Experience
from core.domain.health import HealthIssue, HealthSeverity
from core.domain.knowledge import Knowledge
from core.domain.project import Project, RiskLevel, Task, TaskStatus
from core.domain.runtime import ContextPack, Job, ToolDefinition
from core.domain.source import Source
from core.ports.logging import LogChannel
from core.services.capabilities import CapabilityService
from core.services.curation import CurationService
from core.services.feedback import DecisionService, FeedbackService
from core.services.health import HealthService
from core.services.ingestion import IngestionFailedError, IngestionService
from core.services.projects import ProjectService
from core.services.reflection import ReflectionService
from core.services.runtime import ContextCompiler, TaskRuntime
from parsers.pdf import PDFParser
from parsers.registry import ParserRegistry
from parsers.text import MarkdownParser, TextParser

ResultT = TypeVar("ResultT")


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
        self._mutation_lock = canonical_lock(self.brain_root)
        self.audit_repository = JsonlAuditRepository(
            self.brain_root / "99_system" / "audit"
        )
        startup_issues: list[HealthIssue] = []
        try:
            self.operational_logger = JsonlOperationalLogger(
                self.root / "data" / "logs"
            )
        except OSError as error:
            self.operational_logger = NullOperationalLogger()
            startup_issues.append(
                HealthIssue(
                    kind="operational_logging_unavailable",
                    severity=HealthSeverity.WARNING,
                    detail=(
                        "operational logger could not initialize; canonical work remains "
                        f"available: {type(error).__name__}"
                    ),
                )
            )
        database_path = self.root / "data" / "brain.sqlite"
        with self._mutation_lock:
            self.projection, recovered_paths = open_recovering_projection(database_path)

            def canonical_repository(model):
                return YamlFileRepository(
                    model,
                    self.layout,
                    self.audit_repository,
                    mutation_lock=self._mutation_lock,
                )

            canonical_repositories = {
                "source": canonical_repository(Source),
                "knowledge": canonical_repository(Knowledge),
                "experience": canonical_repository(Experience),
                "decision": canonical_repository(Decision),
                "rule": canonical_repository(PreventionRule),
                "sop": canonical_repository(SOP),
                "skill": canonical_repository(Skill),
                "capability": canonical_repository(Capability),
                "project": canonical_repository(Project),
                "task": canonical_repository(Task),
                "context": canonical_repository(ContextPack),
                "job": canonical_repository(Job),
                "tool": canonical_repository(ToolDefinition),
            }
            canonical_items = []
            canonical_load_failed = False
            for repository_instance in canonical_repositories.values():
                try:
                    canonical_items.extend(repository_instance.list())
                except Exception:
                    canonical_load_failed = True
            if not canonical_load_failed:
                try:
                    projection_issues = self.projection.check_consistency(canonical_items)
                except DatabaseError:
                    self.projection, additionally_recovered = recover_projection(
                        self.projection, database_path
                    )
                    recovered_paths.extend(additionally_recovered)
                    projection_issues = ["projection recovered"]
                if projection_issues:
                    self.projection.rebuild(canonical_items)
            self.repositories = {
                name: ProjectedRepository(repository, self.projection)
                for name, repository in canonical_repositories.items()
            }

        self.staging_store = FileStagingStore(
            self.brain_root, mutation_lock=self._mutation_lock
        )
        self.reflection_store = FileReflectionStore(
            self.brain_root, mutation_lock=self._mutation_lock
        )
        self.ingestion_service = IngestionService(
            source_repository=self.repositories["source"],
            job_repository=self.repositories["job"],
            raw_store=FileRawStore(
                self.brain_root, mutation_lock=self._mutation_lock
            ),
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
        self.reflection_service = ReflectionService(
            task_repository=self.repositories["task"],
            capability_repository=self.repositories["capability"],
            sop_repository=self.repositories["sop"],
            store=self.reflection_store,
        )
        with self._mutation_lock:
            try:
                recoverable_experiences = self.repositories["experience"].list()
            except Exception:
                reflection_recovery_failures = []
            else:
                reflection_recovery_failures = (
                    self.reflection_service.recover_incomplete(recoverable_experiences)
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
        self.health_service = HealthService(
            repositories=self.repositories,
            index=self.projection,
            probe=FileHealthProbe(self.brain_root),
            audit_repository=self.audit_repository,
            initial_issues=[
                *startup_issues,
                *(
                    [
                    HealthIssue(
                        kind="projection_recovered",
                        severity=HealthSeverity.WARNING,
                        detail=(
                            "corrupt rebuildable projection was quarantined and rebuilt: "
                            + ", ".join(path.name for path in recovered_paths)
                        ),
                    )
                    ]
                    if recovered_paths
                    else []
                ),
                *(
                    [
                        HealthIssue(
                            kind="reflection_recovery_failed",
                            severity=HealthSeverity.ERROR,
                            object_id=experience_id,
                            detail="missing reflection could not be recovered at startup",
                        )
                        for experience_id in reflection_recovery_failures
                    ]
                ),
            ],
        )

    def ingest(self, location: str, *, kind: str, promote: bool = False) -> dict[str, Any]:
        return self._run_operation(
            "ingest",
            {"location": location, "kind": kind, "promote": promote},
            lambda: self._ingest(location, kind=kind, promote=promote),
        )

    def _ingest(self, location: str, *, kind: str, promote: bool) -> dict[str, Any]:
        try:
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
        except IngestionFailedError as error:
            job = _json(self.repositories["job"].get(error.job_id))
            self._log_operational(
                LogChannel.JOB,
                "ingestion",
                {
                    "job_id": job["id"],
                    "source_id": job["source_id"],
                    "state": job["state"],
                    "retryable": job["retryable"],
                },
                correlation_id=f"job-{job['id']}",
            )
            raise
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
        self._log_operational(
            LogChannel.JOB,
            "ingestion",
            {
                "job_id": output["job_id"],
                "source_id": output["source_id"],
                "state": output["status"],
                "deduplicated": output["deduplicated"],
            },
            correlation_id=f"job-{output['job_id']}",
        )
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
        with self._mutation_lock:
            return self._curate_locked(
                candidate_id,
                decision=decision,
                target_id=target_id,
                reason=reason,
                conflict=conflict,
            )

    def _curate_locked(
        self,
        candidate_id: str,
        *,
        decision: CuratorDecision,
        target_id: str | None,
        reason: str,
        conflict: bool = False,
    ) -> dict[str, Any]:
        if candidate_id.startswith("reflection_"):
            if target_id is not None or conflict:
                raise ValueError("reflection curation does not accept target or conflict")
            return _json(
                self.reflection_service.resolve(
                    candidate_id,
                    decision,
                    actor="user",
                    reason=reason,
                )
            )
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
        return self._run_operation(
            "feedback",
            {
                "kind": kind,
                "project_id": fields.get("project_id"),
                "task_id": fields.get("task_id"),
            },
            lambda: self._feedback(kind=kind, **fields),
        )

    def _feedback(self, *, kind: str, **fields) -> dict[str, Any]:
        with self._mutation_lock:
            return self._feedback_locked(kind=kind, **fields)

    def _feedback_locked(self, *, kind: str, **fields) -> dict[str, Any]:
        project = self.repositories["project"].get(fields["project_id"])
        task = self.repositories["task"].get(fields["task_id"])
        if task.project_id != project.id:
            raise ValueError("feedback Task does not belong to the selected Project")
        if kind == "success":
            verified = (
                task.status is TaskStatus.COMPLETED
                and task.evaluation.get("passed") is True
                and bool(fields["evidence"])
            )
            experience = self.feedback_service.record_success(
                actor="user",
                verification_status="passed" if verified else "unverified",
                **fields,
            )
            output = _json(experience)
            output["reflection"] = _json(
                self.reflection_service.reflect_success(experience)
            )
            return output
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
        with self._mutation_lock:
            return _json(self.health_service.report())

    def audit(self) -> list[dict[str, Any]]:
        with self._mutation_lock:
            return _json(self.audit_repository.query())

    def inbox(self) -> list[dict[str, Any]]:
        return [
            *(
                {"kind": "knowledge", "candidate": _json(item)}
                for item in self.staging_store.list()
            ),
            *(
                {"kind": "reflection", "candidate": _json(item)}
                for item in self.reflection_store.list()
            ),
        ]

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

    def _run_operation(
        self,
        event: str,
        fields: dict[str, Any],
        action: Callable[[], ResultT],
    ) -> ResultT:
        correlation_id = f"runtime-{uuid4().hex}"
        self._log_operational(
            LogChannel.RUNTIME,
            event,
            {**fields, "state": "started"},
            correlation_id=correlation_id,
        )
        try:
            result = action()
        except Exception as error:
            failure = {
                **fields,
                "state": "failed",
                "error_type": type(error).__name__,
                "error": str(error),
            }
            self._log_operational(
                LogChannel.RUNTIME,
                event,
                failure,
                correlation_id=correlation_id,
            )
            self._log_operational(
                LogChannel.ERROR,
                event,
                failure,
                correlation_id=correlation_id,
            )
            raise
        self._log_operational(
            LogChannel.RUNTIME,
            event,
            {**fields, "state": "completed"},
            correlation_id=correlation_id,
        )
        return result

    def _log_operational(
        self,
        channel: LogChannel,
        event: str,
        fields: dict[str, Any],
        *,
        correlation_id: str,
    ) -> None:
        try:
            self.operational_logger.log(
                channel,
                event,
                fields,
                correlation_id=correlation_id,
            )
        except Exception:
            return


def build_application(root: Path) -> BrainApplication:
    return BrainApplication(root)
