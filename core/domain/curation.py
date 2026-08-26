from datetime import datetime
from enum import StrEnum

from pydantic import Field

from core.domain.common import StrictModel
from core.domain.ids import KnowledgeId


class CuratorDecision(StrEnum):
    REJECT = "reject"
    MERGE = "merge"
    UPDATE = "update"
    KEEP = "keep"
    PROMOTE = "promote"
    ASK_USER = "ask_user"


class MatchEvidence(StrictModel):
    knowledge_id: KnowledgeId
    score: float = Field(ge=0, le=1)
    reasons: list[str] = Field(default_factory=list)


class CurationRecommendation(StrictModel):
    decision: CuratorDecision
    matches: list[MatchEvidence] = Field(default_factory=list)
    reason: str = Field(min_length=1)


class CurationRecord(StrictModel):
    candidate_id: KnowledgeId
    decision: CuratorDecision
    target_id: KnowledgeId | None = None
    actor: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    conflict: bool = False
    created_at: datetime
