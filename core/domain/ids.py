from collections.abc import Callable
from typing import Annotated, TypeAlias
from uuid import uuid4

from pydantic import AfterValidator

ID_PREFIXES = frozenset(
    {
        "src",
        "knw",
        "exp",
        "dec",
        "rule",
        "sop",
        "skill",
        "cap",
        "prj",
        "task",
        "ctx",
        "agent",
        "tool",
        "audit",
        "job",
    }
)


def new_id(prefix: str) -> str:
    if prefix not in ID_PREFIXES:
        raise ValueError(f"Unsupported ID prefix: {prefix}")
    return f"{prefix}_{uuid4().hex}"


def _prefixed_id(prefix: str) -> Callable[[str], str]:
    expected_length = len(prefix) + 33

    def validate(value: str) -> str:
        if len(value) != expected_length or not value.startswith(f"{prefix}_"):
            raise ValueError(f"ID must use {prefix}_ followed by 32 lowercase hex digits")
        suffix = value[len(prefix) + 1 :]
        if any(character not in "0123456789abcdef" for character in suffix):
            raise ValueError(f"ID must use {prefix}_ followed by 32 lowercase hex digits")
        return value

    return validate


SourceId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("src"))]
KnowledgeId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("knw"))]
ExperienceId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("exp"))]
DecisionId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("dec"))]
RuleId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("rule"))]
SopId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("sop"))]
SkillId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("skill"))]
CapabilityId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("cap"))]
ProjectId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("prj"))]
TaskId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("task"))]
ContextPackId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("ctx"))]
AgentId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("agent"))]
ToolId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("tool"))]
AuditId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("audit"))]
JobId: TypeAlias = Annotated[str, AfterValidator(_prefixed_id("job"))]

AnyObjectId: TypeAlias = (
    SourceId
    | KnowledgeId
    | ExperienceId
    | DecisionId
    | RuleId
    | SopId
    | SkillId
    | CapabilityId
    | ProjectId
    | TaskId
    | ContextPackId
    | AgentId
    | ToolId
    | AuditId
    | JobId
)
