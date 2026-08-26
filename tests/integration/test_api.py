from pathlib import Path

from fastapi.testclient import TestClient

from interfaces.api import create_api


def test_required_api_contract_uses_real_persisted_services(tmp_path: Path) -> None:
    article = tmp_path / "files.md"
    article.write_text(
        "# Canonical Files\n\nFiles are canonical and indexes are rebuildable.\n",
        encoding="utf-8",
    )
    with TestClient(create_api(tmp_path)) as client:
        created = client.post(
            "/api/projects",
            json={
                "name": "API Project",
                "goal": "Exercise API",
                "current_state": "M9",
                "constraints": ["Files are canonical"],
                "locked_items": ["CONSTITUTION.md"],
                "next_recommended_action": "Create a task",
            },
        )
        assert created.status_code == 201
        project_id = created.json()["id"]
        assert client.get("/api/projects").json()[0]["id"] == project_id
        assert client.get(f"/api/projects/{project_id}").json()["goal"] == "Exercise API"

        task_response = client.post(
            "/api/tasks",
            json={
                "request": "Edit one UI page",
                "project_id": project_id,
                "task_type": "ui_page_edit",
                "goal": "Make a scoped edit",
                "constraints": ["Preserve navigation"],
                "risk_level": "medium",
                "acceptance_criteria": ["Only the page changes"],
                "permissions": ["Edit Page.tsx"],
                "prohibited_actions": ["Do not publish"],
            },
        )
        assert task_response.status_code == 201
        task_id = task_response.json()["task"]["id"]
        fetched_task = client.get(f"/api/tasks/{task_id}")
        assert fetched_task.status_code == 200
        assert fetched_task.json()["context"]["acceptance_criteria"] == [
            "Only the page changes"
        ]

        feedback = client.post(
            "/api/feedback",
            json={
                "kind": "error",
                "project_id": project_id,
                "task_id": task_id,
                "title": "Sidebar changed",
                "context": "A scoped page edit",
                "expected": "Only page changes",
                "actual": "Sidebar changed too",
                "root_causes": ["Missing allowlist"],
                "resolution": "Restore Sidebar",
                "lesson": "Protect locked files",
                "rule_name": "Protect Sidebar",
                "rule_text": "Do not edit Sidebar without approval.",
                "task_types": ["ui_page_edit"],
                "keywords": ["sidebar"],
                "severity": "veto",
            },
        )
        assert feedback.status_code == 201
        assert feedback.json()["rule_id"].startswith("rule_")

        ingested = client.post(
            "/api/ingest",
            json={"location": str(article), "kind": "file", "promote": True},
        )
        assert ingested.status_code == 201
        assert ingested.json()["curation"][0]["resolved"] is True
        search = client.get("/api/search", params={"q": "canonical"})
        assert search.status_code == 200
        assert any(item["object_type"] == "knowledge" for item in search.json())
        ask = client.post("/api/ask", json={"query": "canonical"})
        assert ask.status_code == 200
        assert ask.json()["status"] == "available"

        assert client.get("/api/capabilities").json() == []
        health = client.get("/api/health").json()
        assert health["status"] == "healthy"
        assert health["counts"]["issues"] == 0
        assert len(client.get("/api/audit").json()) > 0
        assert client.get("/api/inbox").json() == []
        assert len(client.get("/api/knowledge").json()) == 1
        assert len(client.get("/api/experience").json()) == 1
        settings = client.get("/api/settings").json()
        assert settings["model_provider"] == "not_configured"
        assert settings["agent_execution"] == "manual_handoff"


def test_api_reports_unknown_and_invalid_resources_explicitly(tmp_path: Path) -> None:
    with TestClient(create_api(tmp_path)) as client:
        missing = client.get(
            "/api/tasks/task_0123456789abcdef0123456789abcdef"
        )
        assert missing.status_code == 404
        assert missing.json() == {"detail": "resource not found"}
        invalid = client.post("/api/tasks", json={"request": "missing fields"})
        assert invalid.status_code == 422
