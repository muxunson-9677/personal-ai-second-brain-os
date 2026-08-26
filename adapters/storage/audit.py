import json
import os
from pathlib import Path

from pydantic import ValidationError

from core.domain.audit import AuditAction, AuditEvent


class AuditLogCorruptionError(RuntimeError):
    pass


class JsonlAuditRepository:
    def __init__(self, audit_directory: Path) -> None:
        self.audit_directory = audit_directory

    def append(self, event: AuditEvent) -> None:
        self.audit_directory.mkdir(parents=True, exist_ok=True)
        path = self.audit_directory / f"{event.created_at.date().isoformat()}.jsonl"
        payload = json.dumps(
            event.model_dump(mode="json"),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        with path.open("a", encoding="utf-8", newline="") as stream:
            stream.write(payload)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())

    def query(
        self,
        *,
        object_id: str | None = None,
        correlation_id: str | None = None,
        action: AuditAction | None = None,
    ) -> list[AuditEvent]:
        if not self.audit_directory.exists():
            return []
        events: list[AuditEvent] = []
        for path in sorted(self.audit_directory.glob("*.jsonl")):
            with path.open("r", encoding="utf-8") as stream:
                for line_number, line in enumerate(stream, start=1):
                    try:
                        event = AuditEvent.model_validate_json(line)
                    except (ValidationError, ValueError) as error:
                        raise AuditLogCorruptionError(
                            f"Malformed audit event in {path.name} at line {line_number}"
                        ) from error
                    if object_id is not None and event.object_id != object_id:
                        continue
                    if (
                        correlation_id is not None
                        and event.correlation_id != correlation_id
                    ):
                        continue
                    if action is not None and event.action is not action:
                        continue
                    events.append(event)
        return events
