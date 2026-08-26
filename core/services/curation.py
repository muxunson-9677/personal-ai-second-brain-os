import re
from collections.abc import Iterable
from collections.abc import Callable
from datetime import datetime

from pydantic import Field

from core.domain.curation import (
    CurationRecord,
    CurationRecommendation,
    CuratorDecision,
    MatchEvidence,
)
from core.domain.common import Provenance, StrictModel, utc_now
from core.domain.ids import KnowledgeId
from core.domain.knowledge import (
    ConflictState,
    Knowledge,
    KnowledgeStatus,
)
from core.ports.ingestion import StagingStore
from core.ports.repositories import KnowledgeRepository


def _normalize(value: str) -> str:
    return "".join(character for character in value.casefold() if character.isalnum())


def _terms(value: str) -> set[str]:
    lowered = value.casefold()
    terms = set(re.findall(r"[a-z0-9]+", lowered))
    cjk = "".join(
        character for character in lowered if "\u3400" <= character <= "\u9fff"
    )
    terms.update(cjk[index : index + 2] for index in range(max(0, len(cjk) - 1)))
    return {term for term in terms if term}


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


class KnowledgeMatcher:
    def match(
        self, candidate: Knowledge, existing: Iterable[Knowledge]
    ) -> list[MatchEvidence]:
        matches: list[MatchEvidence] = []
        candidate_title = _normalize(candidate.title)
        candidate_keywords = {keyword.casefold() for keyword in candidate.keywords}
        candidate_terms = _terms(f"{candidate.summary} {candidate.body}")
        for knowledge in existing:
            reasons: list[str] = []
            score = 0.0
            if candidate_title and candidate_title == _normalize(knowledge.title):
                score += 0.55
                reasons.append("normalized_title")
            keyword_overlap = _jaccard(
                candidate_keywords,
                {keyword.casefold() for keyword in knowledge.keywords},
            )
            if keyword_overlap:
                score += 0.2 * keyword_overlap
                reasons.append("keyword_overlap")
            text_overlap = _jaccard(
                candidate_terms, _terms(f"{knowledge.summary} {knowledge.body}")
            )
            if text_overlap:
                score += 0.25 * text_overlap
                reasons.append("text_overlap")
            matches.append(
                MatchEvidence(
                    knowledge_id=knowledge.id,
                    score=min(round(score, 6), 1.0),
                    reasons=reasons,
                )
            )
        return sorted(matches, key=lambda match: (-match.score, match.knowledge_id))

    def recommend(
        self, candidate: Knowledge, existing: Iterable[Knowledge]
    ) -> CurationRecommendation:
        existing_items = list(existing)
        matches = self.match(candidate, existing_items)
        if not matches or matches[0].score < 0.35:
            return CurationRecommendation(
                decision=CuratorDecision.PROMOTE,
                matches=matches,
                reason="no sufficiently related canonical Knowledge",
            )
        target = next(
            item for item in existing_items if item.id == matches[0].knowledge_id
        )
        if (
            _normalize(candidate.title) == _normalize(target.title)
            and _normalize(candidate.body) == _normalize(target.body)
        ):
            return CurationRecommendation(
                decision=CuratorDecision.MERGE,
                matches=matches,
                reason="same normalized title and content; merge provenance",
            )
        return CurationRecommendation(
            decision=CuratorDecision.ASK_USER,
            matches=matches,
            reason="related content needs an explicit merge, update, or conflict decision",
        )


class CurationOutcome(StrictModel):
    decision: CuratorDecision
    candidate_id: KnowledgeId
    knowledge_id: KnowledgeId | None = None
    knowledge_version: int | None = Field(default=None, ge=1)
    resolved: bool


class CurationService:
    def __init__(
        self,
        *,
        knowledge_repository: KnowledgeRepository,
        staging_store: StagingStore,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.knowledge_repository = knowledge_repository
        self.staging_store = staging_store
        self.clock = clock

    def apply(
        self,
        candidate_id: str,
        decision: CuratorDecision,
        *,
        actor: str,
        reason: str,
        target_id: str | None = None,
        conflict: bool = False,
    ) -> CurationOutcome:
        candidate = self.staging_store.get(candidate_id)
        now = self.clock()
        canonical: Knowledge | None = None
        if decision is CuratorDecision.PROMOTE:
            if target_id is not None:
                raise ValueError("PROMOTE does not accept target_id")
            canonical = self._promoted(candidate, actor, reason, now, conflict)
            canonical = self.knowledge_repository.create(
                canonical, actor=actor, reason=reason
            )
        elif decision in {CuratorDecision.MERGE, CuratorDecision.UPDATE}:
            if target_id is None:
                raise ValueError(f"{decision.value.upper()} requires target_id")
            target = self.knowledge_repository.get(target_id)
            if decision is CuratorDecision.MERGE:
                canonical = self._merged(
                    target, candidate, actor, reason, now, conflict
                )
            else:
                canonical = self._updated(
                    target, candidate, actor, reason, now, conflict
                )
            canonical = self.knowledge_repository.update(
                canonical, actor=actor, reason=reason
            )
        elif target_id is not None:
            raise ValueError(f"{decision.value.upper()} does not accept target_id")

        resolved = decision in {
            CuratorDecision.REJECT,
            CuratorDecision.MERGE,
            CuratorDecision.UPDATE,
            CuratorDecision.PROMOTE,
        }
        self.staging_store.record_decision(
            CurationRecord(
                candidate_id=candidate.id,
                decision=decision,
                target_id=canonical.id if canonical and canonical.id != candidate.id else target_id,
                actor=actor,
                reason=reason,
                conflict=conflict,
                created_at=now,
            ),
            resolve=resolved,
        )
        return CurationOutcome(
            decision=decision,
            candidate_id=candidate.id,
            knowledge_id=canonical.id if canonical else None,
            knowledge_version=canonical.version if canonical else None,
            resolved=resolved,
        )

    @staticmethod
    def _promoted(
        candidate: Knowledge,
        actor: str,
        reason: str,
        now: datetime,
        conflict: bool,
    ) -> Knowledge:
        data = candidate.model_dump(mode="python")
        data.update(
            {
                "status": KnowledgeStatus.VERIFIED,
                "conflict_state": (
                    ConflictState.POTENTIAL if conflict else candidate.conflict_state
                ),
                "updated_at": now,
                "provenance": Provenance(
                    actor=actor, source_ids=candidate.sources, reason=reason
                ),
            }
        )
        return Knowledge.model_validate(data)

    @staticmethod
    def _merged(
        target: Knowledge,
        candidate: Knowledge,
        actor: str,
        reason: str,
        now: datetime,
        conflict: bool,
    ) -> Knowledge:
        body = target.body
        if _normalize(candidate.body) not in _normalize(target.body):
            body = f"{target.body}\n\n{candidate.body}"
        sources = sorted(set(target.sources) | set(candidate.sources))
        data = target.model_dump(mode="python")
        data.update(
            {
                "version": target.version + 1,
                "updated_at": now,
                "body": body,
                "keywords": sorted(set(target.keywords) | set(candidate.keywords)),
                "sources": sources,
                "confidence": max(target.confidence, candidate.confidence),
                "conflict_state": (
                    ConflictState.POTENTIAL if conflict else target.conflict_state
                ),
                "provenance": Provenance(
                    actor=actor, source_ids=sources, reason=reason
                ),
            }
        )
        return Knowledge.model_validate(data)

    @staticmethod
    def _updated(
        target: Knowledge,
        candidate: Knowledge,
        actor: str,
        reason: str,
        now: datetime,
        conflict: bool,
    ) -> Knowledge:
        sources = sorted(set(target.sources) | set(candidate.sources))
        data = target.model_dump(mode="python")
        data.update(
            {
                "version": target.version + 1,
                "updated_at": now,
                "type": candidate.type,
                "title": candidate.title,
                "summary": candidate.summary,
                "body": candidate.body,
                "domains": candidate.domains,
                "keywords": candidate.keywords,
                "sources": sources,
                "confidence": candidate.confidence,
                "validity": candidate.validity,
                "conflict_state": (
                    ConflictState.POTENTIAL if conflict else candidate.conflict_state
                ),
                "provenance": Provenance(
                    actor=actor, source_ids=sources, reason=reason
                ),
            }
        )
        return Knowledge.model_validate(data)
