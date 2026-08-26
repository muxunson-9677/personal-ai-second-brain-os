from datetime import datetime
from enum import StrEnum

from pydantic import Field

from core.domain.common import DomainObject, Relation, StrictModel
from core.domain.ids import KnowledgeId, SourceId


class KnowledgeType(StrEnum):
    CONCEPT = "concept"
    PRINCIPLE = "principle"
    METHOD = "method"
    FRAMEWORK = "framework"
    TOOL = "tool"
    PATTERN = "pattern"
    ANTI_PATTERN = "anti_pattern"
    CASE = "case"
    COMPARISON = "comparison"
    RESEARCH_FINDING = "research_finding"
    BEST_PRACTICE = "best_practice"
    REFERENCE = "reference"


class KnowledgeStatus(StrEnum):
    CANDIDATE = "candidate"
    VERIFIED = "verified"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"


class ConflictState(StrEnum):
    NONE = "none"
    POTENTIAL = "potential"
    CONFIRMED = "confirmed"
    RESOLVED = "resolved"


class Validity(StrictModel):
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    stale: bool = False


class Knowledge(DomainObject):
    id: KnowledgeId
    type: KnowledgeType
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    body: str = Field(min_length=1)
    domains: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    sources: list[SourceId] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    status: KnowledgeStatus
    validity: Validity = Field(default_factory=Validity)
    conflict_state: ConflictState = ConflictState.NONE
    importance: int = Field(default=5, ge=0, le=10)
    relations: list[Relation] = Field(default_factory=list)
