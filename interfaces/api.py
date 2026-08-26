from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import Field, model_validator

from adapters.storage.repositories import ObjectNotFoundError
from application.composition import BrainApplication, build_application
from core.domain.common import StrictModel
from core.domain.curation import CuratorDecision
from core.domain.project import RiskLevel
from core.services.ingestion import URLFetcherNotConfiguredError
from core.services.projects import ProjectNotFoundError


class IngestRequest(StrictModel):
    location: str = Field(min_length=1)
    kind: Literal["file", "folder", "repository", "url"] = "file"
    promote: bool = False


class AskRequest(StrictModel):
    query: str = Field(min_length=1)


class ProjectCreateRequest(StrictModel):
    name: str = Field(min_length=1)
    goal: str = Field(min_length=1)
    current_state: str = Field(min_length=1)
    constraints: list[str] = Field(default_factory=list)
    locked_items: list[str] = Field(default_factory=list)
    next_recommended_action: str = Field(min_length=1)


class TaskCreateRequest(StrictModel):
    request: str = Field(min_length=1)
    project_id: str | None = None
    task_type: str | None = None
    goal: str = Field(min_length=1)
    constraints: list[str] = Field(default_factory=list)
    risk_level: RiskLevel = RiskLevel.LOW
    required_capability_ids: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    prohibited_actions: list[str] = Field(default_factory=list)


class FeedbackRequest(StrictModel):
    kind: Literal["success", "error"]
    project_id: str
    task_id: str
    title: str = Field(min_length=1)
    context: str = Field(min_length=1)
    actual: str = Field(min_length=1)
    lesson: str = Field(min_length=1)
    evidence: list[str] = Field(default_factory=list)
    expected: str = ""
    root_causes: list[str] = Field(default_factory=list)
    resolution: str = ""
    rule_name: str = ""
    rule_text: str = ""
    task_types: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    severity: Literal["advisory", "required", "veto"] = "required"

    @model_validator(mode="after")
    def require_error_fields(self) -> "FeedbackRequest":
        if self.kind == "error" and not all(
            [
                self.expected,
                self.resolution,
                self.rule_name,
                self.rule_text,
                self.task_types or self.keywords,
            ]
        ):
            raise ValueError("error feedback requires rule and prevention fields")
        return self


class CurateRequest(StrictModel):
    decision: CuratorDecision
    target_id: str | None = None
    reason: str = Field(min_length=1)
    conflict: bool = False


def create_api(data_root: Path) -> FastAPI:
    application = build_application(data_root)
    api = FastAPI(title="Personal AI Second Brain OS", version="0.1.0")
    api.state.brain = application

    def brain(request: Request) -> BrainApplication:
        return request.app.state.brain

    @api.exception_handler(ObjectNotFoundError)
    @api.exception_handler(ProjectNotFoundError)
    @api.exception_handler(FileNotFoundError)
    async def not_found(_request: Request, _error: Exception) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": "resource not found"})

    @api.exception_handler(URLFetcherNotConfiguredError)
    async def not_configured(_request: Request, _error: Exception) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "not configured"})

    @api.get("/api/search")
    def search(request: Request, q: str = Query(min_length=1), limit: int = Query(20, ge=1, le=100)):
        return brain(request).search(q, limit=limit)

    @api.post("/api/ask")
    def ask(payload: AskRequest, request: Request):
        return brain(request).ask(payload.query)

    @api.post("/api/ingest", status_code=201)
    def ingest(payload: IngestRequest, request: Request):
        return brain(request).ingest(
            payload.location, kind=payload.kind, promote=payload.promote
        )

    @api.get("/api/projects")
    def projects(request: Request):
        return brain(request).list_projects()

    @api.post("/api/projects", status_code=201)
    def create_project(payload: ProjectCreateRequest, request: Request):
        project = brain(request).create_project(
            **payload.model_dump(mode="python"), actor="user"
        )
        return project.model_dump(mode="json")

    @api.get("/api/projects/{identifier}")
    def get_project(identifier: str, request: Request):
        return brain(request).continue_project(identifier)

    @api.post("/api/tasks", status_code=201)
    def create_task(payload: TaskCreateRequest, request: Request):
        return brain(request).create_task(**payload.model_dump(mode="python"))

    @api.get("/api/tasks/{task_id}")
    def get_task(task_id: str, request: Request):
        return brain(request).get_task(task_id)

    @api.post("/api/feedback", status_code=201)
    def feedback(payload: FeedbackRequest, request: Request):
        data = payload.model_dump(mode="python")
        kind = data.pop("kind")
        if kind == "success":
            for key in (
                "expected",
                "root_causes",
                "resolution",
                "rule_name",
                "rule_text",
                "task_types",
                "keywords",
                "severity",
            ):
                data.pop(key)
        else:
            data.pop("evidence")
        return brain(request).feedback(kind=kind, **data)

    @api.get("/api/capabilities")
    def capabilities(request: Request):
        return brain(request).capabilities()

    @api.get("/api/health")
    def health(request: Request):
        return brain(request).health()

    @api.get("/api/audit")
    def audit(request: Request):
        return brain(request).audit()

    @api.get("/api/inbox")
    def inbox(request: Request):
        return brain(request).inbox()

    @api.post("/api/inbox/{candidate_id}/curate", status_code=201)
    def curate(candidate_id: str, payload: CurateRequest, request: Request):
        return brain(request).curate(
            candidate_id,
            decision=payload.decision,
            target_id=payload.target_id,
            reason=payload.reason,
            conflict=payload.conflict,
        )

    @api.get("/api/knowledge")
    def knowledge(request: Request):
        return brain(request).knowledge()

    @api.get("/api/experience")
    def experience(request: Request):
        return brain(request).experiences()

    @api.get("/api/settings")
    def settings(request: Request):
        return brain(request).settings()

    return api


def default_api() -> FastAPI:
    return create_api(Path(os.environ.get("SECOND_BRAIN_ROOT", Path.cwd())))
