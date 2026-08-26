from pathlib import Path
from typing import Protocol

from core.domain.runtime import ExecutionPackage


class AgentAdapter(Protocol):
    def export(self, package: ExecutionPackage) -> Path: ...
