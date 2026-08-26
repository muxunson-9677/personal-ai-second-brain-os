import json
from pathlib import Path

from typer.testing import CliRunner

from interfaces.cli import cli


runner = CliRunner()


def invoke(root: Path, *arguments: str):
    result = runner.invoke(cli, ["--root", str(root), *arguments])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def test_cli_commands_work_independently_with_stable_json(tmp_path: Path) -> None:
    article = tmp_path / "context.md"
    article.write_text(
        "# Relevant Context\n\nContext must be selected by relevance.\n",
        encoding="utf-8",
    )
    project = invoke(
        tmp_path,
        "project",
        "create",
        "--name",
        "CLI Project",
        "--goal",
        "Prove independent operation",
        "--state",
        "M9",
        "--next-action",
        "Run task",
        "--json",
    )
    project_id = project["id"]
    task = invoke(
        tmp_path,
        "task",
        "Prepare a scoped change",
        "--project",
        project_id,
        "--goal",
        "Prepare safely",
        "--task-type",
        "general_task",
        "--acceptance",
        "No collateral changes",
        "--json",
    )
    task_id = task["task"]["id"]
    assert task["context"]["task_id"] == task_id
    assert task["handoff"]["status"] == "ready_for_handoff"

    resumed = invoke(tmp_path, "continue", project_id, "--json")
    assert resumed["goal"] == "Prove independent operation"
    assert any(item["id"] == task_id for item in resumed["pending_tasks"])

    feedback = invoke(
        tmp_path,
        "feedback",
        "success",
        "--project",
        project_id,
        "--task",
        task_id,
        "--title",
        "Scoped change worked",
        "--actual",
        "Only intended files changed",
        "--lesson",
        "Keep scope explicit",
        "--evidence",
        "test:passed",
        "--json",
    )
    assert feedback["type"] == "success"

    ingested = invoke(
        tmp_path, "ingest", str(article), "--promote", "--json"
    )
    assert ingested["status"] == "completed"
    assert len(ingested["curation"]) == 1
    assert invoke(tmp_path, "search", "relevance", "--json")[0]["object_type"] == "knowledge"
    assert invoke(tmp_path, "ask", "relevance", "--json")["status"] == "available"
    assert invoke(tmp_path, "capabilities", "--json") == []
    health = invoke(tmp_path, "health", "--json")
    assert health["status"] == "healthy"
    assert health["counts"]["staging_candidates"] == 0
    assert invoke(tmp_path, "project", "list", "--json")[0]["id"] == project_id
