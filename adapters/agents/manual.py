from pathlib import Path

from adapters.storage.atomic import atomic_write_text
from core.domain.runtime import ExecutionPackage


def _section(title: str, values: list[str]) -> list[str]:
    return [f"## {title}", "", *(f"- {value}" for value in values or ["None"]), ""]


class ManualHandoffAdapter:
    def __init__(self, output_root: Path) -> None:
        self.output_root = output_root

    def export(self, package: ExecutionPackage) -> Path:
        path = self.output_root / package.task_id / "execution-package.md"
        lines = [
            "# Execution Package",
            "",
            "Status: Ready for handoff",
            "Target: Any compatible agent",
            "",
            "## Task",
            "",
            f"- ID: {package.task_id}",
            f"- Type: {package.task_type}",
            f"- Goal: {package.goal}",
            f"- Original request: {package.request}",
            f"- Project state: {package.project_current_state or 'Not assigned'}",
            f"- Recommended next action: {package.next_recommended_action or 'None'}",
            "",
            *_section("Constraints", package.constraints),
            *_section("LOCKs", [f"LOCK: {item}" for item in package.locked_items]),
            *_section("Acceptance criteria", package.acceptance_criteria),
            *_section("Permissions", package.permissions),
            *_section("Prohibited actions", package.prohibited_actions),
            "## Relevant context",
            "",
        ]
        for item in package.context_items:
            lines.extend(
                [
                    f"### {item.kind}: {item.title}",
                    "",
                    f"- Object: {item.object_id}@{item.object_version}",
                    f"- Selected because: {', '.join(item.reasons)}",
                    "",
                    item.content,
                    "",
                ]
            )
        lines.extend(_section("Execution plan", package.execution_plan))
        lines.extend(_section("Result contract", package.result_contract))
        atomic_write_text(path, "\n".join(lines).rstrip() + "\n")
        return path
