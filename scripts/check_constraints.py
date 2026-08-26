from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_REVIEW_MAX = 10

REQUIRED_COMMANDS = {
    "ingest",
    "search",
    "ask",
    "task",
    "continue",
    "feedback",
    "capabilities",
    "health",
    "project",
}
REQUIRED_ENDPOINTS = {
    "POST /api/ingest",
    "GET /api/search",
    "POST /api/ask",
    "POST /api/tasks",
    "GET /api/tasks/{task_id}",
    "POST /api/feedback",
    "GET /api/projects",
    "GET /api/projects/{identifier}",
    "POST /api/projects",
    "GET /api/capabilities",
    "GET /api/health",
    "GET /api/audit",
}


def check_constraints() -> list[str]:
    issues: list[str] = []
    core_files = sorted((ROOT / "core").rglob("*.py"))
    forbidden_import = re.compile(
        r"^\s*(?:from|import)\s+(?:adapters|application|interfaces|fastapi|sqlalchemy|typer)\b",
        re.MULTILINE,
    )
    named_runtime = re.compile(r"\b(?:codex|claude|openai|anthropic|obsidian)\b", re.IGNORECASE)
    for path in core_files:
        text = path.read_text(encoding="utf-8")
        if forbidden_import.search(text):
            issues.append(f"core dependency direction violated: {path.relative_to(ROOT)}")
        if named_runtime.search(text):
            issues.append(f"named runtime leaked into Core: {path.relative_to(ROOT)}")

    cli_text = (ROOT / "interfaces" / "cli.py").read_text(encoding="utf-8")
    for command in REQUIRED_COMMANDS:
        if command not in cli_text:
            issues.append(f"required CLI command missing: {command}")

    api_text = (ROOT / "interfaces" / "api.py").read_text(encoding="utf-8")
    route_pairs = {
        f"{match.group(1).upper()} {match.group(2)}"
        for match in re.finditer(r'@api\.(get|post)\("([^"]+)"', api_text)
    }
    for endpoint in REQUIRED_ENDPOINTS - route_pairs:
        issues.append(f"required API endpoint missing: {endpoint}")

    frontend = (ROOT / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    for forbidden in ("executed successfully", "mockData", "fakeData", "98%"):
        if forbidden.casefold() in frontend.casefold():
            issues.append(f"frontend contains forbidden simulated state: {forbidden}")

    for milestone in range(REQUIRED_REVIEW_MAX + 1):
        path = ROOT / "docs" / "architecture-reviews" / f"M{milestone}.md"
        if not path.is_file():
            issues.append(f"direction review missing: M{milestone}")
            continue
        text = path.read_text(encoding="utf-8")
        if "## Fourteen checks" not in text or not all(
            re.search(rf"^{number}\. ", text, re.MULTILINE)
            for number in range(1, 15)
        ):
            issues.append(f"direction review is incomplete: M{milestone}")
    return sorted(issues)


def main() -> None:
    issues = check_constraints()
    print(json.dumps({"status": "pass" if not issues else "fail", "issues": issues}))
    raise SystemExit(1 if issues else 0)


if __name__ == "__main__":
    main()
