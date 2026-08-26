from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from filelock import FileLock

from core.domain.common import utc_now
from core.ports.logging import LogChannel

_SENSITIVE_KEY = re.compile(
    r"(?:^|[_-])(?:api[_-]?key|authorization|credentials?|password|secret|token|cookies?|session(?:id|[_-]?cookie)?|private[_-]?key|headers?)(?:$|[_-])",
    re.IGNORECASE,
)
_SECRET_VALUE = re.compile(
    r"(?:\b(?:sk|pk|api)[-_][A-Za-z0-9_-]{6,}\b|\bBearer\s+[A-Za-z0-9._-]+)",
    re.IGNORECASE,
)
_QUERY_SECRET = re.compile(
    r"([?&](?:access[_-]?token|refresh[_-]?token|api[_-]?key|client[_-]?secret|password|secret|sessionid)=)([^&#\s]+)",
    re.IGNORECASE,
)
_DSN_PASSWORD = re.compile(
    r"(\b[a-z][a-z0-9+.-]*://[^:/@\s]+:)([^@\s/]+)(@)",
    re.IGNORECASE,
)
_COOKIE = re.compile(r"(\b(?:cookie|set-cookie)\s*:\s*)[^\r\n]+", re.IGNORECASE)
_PRIVATE_KEY = re.compile(
    r"-----BEGIN [^-\r\n]*PRIVATE KEY-----.*?-----END [^-\r\n]*PRIVATE KEY-----",
    re.IGNORECASE | re.DOTALL,
)


def _redact_string(value: str) -> str:
    redacted = _PRIVATE_KEY.sub("[REDACTED]", value)
    redacted = _COOKIE.sub(r"\1[REDACTED]", redacted)
    redacted = _DSN_PASSWORD.sub(r"\1[REDACTED]\3", redacted)
    redacted = _QUERY_SECRET.sub(r"\1[REDACTED]", redacted)
    return _SECRET_VALUE.sub("[REDACTED]", redacted)


def _redact(value: Any, *, key: str | None = None) -> Any:
    if key is not None:
        normalized_key = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key)
        if _SENSITIVE_KEY.search(normalized_key):
            return "[REDACTED]"
    if isinstance(value, dict):
        return {str(child_key): _redact(child, key=str(child_key)) for child_key, child in value.items()}
    if isinstance(value, list):
        return [_redact(child) for child in value]
    if isinstance(value, tuple):
        return [_redact(child) for child in value]
    if isinstance(value, str):
        return _redact_string(value)
    return value


class JsonlOperationalLogger:
    def __init__(self, directory: Path, *, clock=utc_now) -> None:
        self.directory = directory
        self.clock = clock
        directory.mkdir(parents=True, exist_ok=True)
        self._lock = FileLock(directory / "operational.lock", timeout=30)

    def log(
        self,
        channel: LogChannel,
        event: str,
        fields: dict[str, Any],
        *,
        correlation_id: str,
    ) -> None:
        timestamp: datetime = self.clock()
        payload = {
            **_redact(fields),
            "timestamp": timestamp.isoformat(),
            "channel": channel.value,
            "event": event,
            "correlation_id": correlation_id,
        }
        line = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        path = self.directory / f"{channel.value}.jsonl"
        with self._lock, path.open("a", encoding="utf-8", newline="") as stream:
            stream.write(line + "\n")
            stream.flush()
            os.fsync(stream.fileno())


class NullOperationalLogger:
    def log(
        self,
        channel: LogChannel,
        event: str,
        fields: dict[str, Any],
        *,
        correlation_id: str,
    ) -> None:
        return None
