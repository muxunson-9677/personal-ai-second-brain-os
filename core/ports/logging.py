from enum import StrEnum
from typing import Any, Protocol


class LogChannel(StrEnum):
    RUNTIME = "runtime"
    ERROR = "error"
    JOB = "job"


class OperationalLogger(Protocol):
    def log(
        self,
        channel: LogChannel,
        event: str,
        fields: dict[str, Any],
        *,
        correlation_id: str,
    ) -> None: ...
