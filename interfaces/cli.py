from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import typer

from application.composition import BrainApplication, build_application
from core.domain.project import RiskLevel

cli = typer.Typer(no_args_is_help=True, help="Personal AI Second Brain OS")
project_cli = typer.Typer(no_args_is_help=True)
feedback_cli = typer.Typer(no_args_is_help=True)
cli.add_typer(project_cli, name="project")
cli.add_typer(feedback_cli, name="feedback")


def _emit(value: Any, json_output: bool) -> None:
    typer.echo(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            indent=None if json_output else 2,
        )
    )


def _app(context: typer.Context) -> BrainApplication:
    return context.ensure_object(dict)["application"]


@cli.callback()
def root(
    context: typer.Context,
    data_root: Path = typer.Option(Path.cwd(), "--root", help="Data directory"),
) -> None:
    context.ensure_object(dict)["application"] = build_application(data_root)


@cli.command()
def ingest(
    context: typer.Context,
    location: str,
    kind: str = typer.Option("file", "--kind"),
    promote: bool = typer.Option(False, "--promote"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(_app(context).ingest(location, kind=kind, promote=promote), json_output)


@cli.command()
def search(
    context: typer.Context,
    query: str,
    limit: int = typer.Option(20, "--limit"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(_app(context).search(query, limit=limit), json_output)


@cli.command()
def ask(
    context: typer.Context,
    query: str,
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(_app(context).ask(query), json_output)


@cli.command("task")
def create_task(
    context: typer.Context,
    request: str,
    goal: str = typer.Option(..., "--goal"),
    project_id: str | None = typer.Option(None, "--project"),
    task_type: str | None = typer.Option(None, "--task-type"),
    constraint: list[str] = typer.Option([], "--constraint"),
    acceptance: list[str] = typer.Option([], "--acceptance"),
    permission: list[str] = typer.Option([], "--permission"),
    prohibited: list[str] = typer.Option([], "--prohibited"),
    risk: RiskLevel = typer.Option(RiskLevel.LOW, "--risk"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    output = _app(context).create_task(
        request=request,
        project_id=project_id,
        task_type=task_type,
        goal=goal,
        constraints=constraint,
        risk_level=risk,
        acceptance_criteria=acceptance,
        permissions=permission,
        prohibited_actions=prohibited,
    )
    _emit(output, json_output)


@cli.command("continue")
def continue_project(
    context: typer.Context,
    identifier: str,
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(_app(context).continue_project(identifier), json_output)


@cli.command()
def capabilities(
    context: typer.Context,
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(_app(context).capabilities(), json_output)


@cli.command()
def health(
    context: typer.Context,
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(_app(context).health(), json_output)


@project_cli.command("create")
def create_project(
    context: typer.Context,
    name: str = typer.Option(..., "--name"),
    goal: str = typer.Option(..., "--goal"),
    state: str = typer.Option(..., "--state"),
    constraint: list[str] = typer.Option([], "--constraint"),
    locked: list[str] = typer.Option([], "--locked"),
    next_action: str = typer.Option(..., "--next-action"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    project = _app(context).create_project(
        name=name,
        goal=goal,
        current_state=state,
        constraints=constraint,
        locked_items=locked,
        next_recommended_action=next_action,
        actor="user",
    )
    _emit(project.model_dump(mode="json"), json_output)


@project_cli.command("list")
def list_projects(
    context: typer.Context,
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(_app(context).list_projects(), json_output)


@project_cli.command("show")
def show_project(
    context: typer.Context,
    identifier: str,
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(_app(context).continue_project(identifier), json_output)


@feedback_cli.command("success")
def success_feedback(
    context: typer.Context,
    project_id: str = typer.Option(..., "--project"),
    task_id: str = typer.Option(..., "--task"),
    title: str = typer.Option(..., "--title"),
    actual: str = typer.Option(..., "--actual"),
    lesson: str = typer.Option(..., "--lesson"),
    evidence: list[str] = typer.Option([], "--evidence"),
    feedback_context: str = typer.Option("Explicit positive feedback", "--context"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(
        _app(context).feedback(
            kind="success",
            title=title,
            project_id=project_id,
            task_id=task_id,
            context=feedback_context,
            actual=actual,
            lesson=lesson,
            evidence=evidence,
        ),
        json_output,
    )


@feedback_cli.command("error")
def error_feedback(
    context: typer.Context,
    project_id: str = typer.Option(..., "--project"),
    task_id: str = typer.Option(..., "--task"),
    title: str = typer.Option(..., "--title"),
    expected: str = typer.Option(..., "--expected"),
    actual: str = typer.Option(..., "--actual"),
    resolution: str = typer.Option(..., "--resolution"),
    lesson: str = typer.Option(..., "--lesson"),
    rule_name: str = typer.Option(..., "--rule-name"),
    rule_text: str = typer.Option(..., "--rule-text"),
    task_type: list[str] = typer.Option([], "--task-type"),
    keyword: list[str] = typer.Option([], "--keyword"),
    root_cause: list[str] = typer.Option([], "--root-cause"),
    severity: str = typer.Option("required", "--severity"),
    feedback_context: str = typer.Option("Explicit error feedback", "--context"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    _emit(
        _app(context).feedback(
            kind="error",
            title=title,
            project_id=project_id,
            task_id=task_id,
            context=feedback_context,
            expected=expected,
            actual=actual,
            root_causes=root_cause,
            resolution=resolution,
            lesson=lesson,
            rule_name=rule_name,
            rule_text=rule_text,
            task_types=task_type,
            keywords=keyword,
            severity=severity,
        ),
        json_output,
    )


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
