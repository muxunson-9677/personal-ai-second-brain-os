from datetime import datetime

from core.domain.common import Provenance
from core.domain.curation import CuratorDecision
from core.domain.knowledge import Knowledge, KnowledgeStatus, KnowledgeType
from core.services.curation import KnowledgeMatcher


def knowledge(
    fixed_time: datetime,
    *,
    object_id: str,
    title: str,
    body: str,
    keywords: list[str],
) -> Knowledge:
    return Knowledge(
        id=object_id,
        type=KnowledgeType.CONCEPT,
        title=title,
        summary=body,
        body=body,
        keywords=keywords,
        sources=["src_0123456789abcdef0123456789abcdef"],
        confidence=0.8,
        status=KnowledgeStatus.CANDIDATE,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=Provenance(actor="system", reason="candidate"),
    )


def test_curator_decisions_are_complete() -> None:
    assert {decision.value for decision in CuratorDecision} == {
        "reject",
        "merge",
        "update",
        "keep",
        "promote",
        "ask_user",
    }


def test_matcher_ranks_title_keyword_and_text_evidence_deterministically(
    fixed_time: datetime,
) -> None:
    candidate = knowledge(
        fixed_time,
        object_id="knw_0123456789abcdef0123456789abcdef",
        title="Context Engineering",
        body="Select relevant task context within a budget.",
        keywords=["context", "relevance"],
    )
    related = knowledge(
        fixed_time,
        object_id="knw_abcdef0123456789abcdef0123456789",
        title="context-engineering",
        body="Relevant context is selected for each task.",
        keywords=["context", "selection"],
    )
    unrelated = knowledge(
        fixed_time,
        object_id="knw_11111111111111111111111111111111",
        title="Audio transcription",
        body="Convert audio into text.",
        keywords=["audio"],
    )

    matches = KnowledgeMatcher().match(candidate, [unrelated, related])

    assert [match.knowledge_id for match in matches] == [related.id, unrelated.id]
    assert matches[0].score > matches[1].score
    assert "normalized_title" in matches[0].reasons


def test_matcher_recommends_merge_ask_or_promote_from_visible_evidence(
    fixed_time: datetime,
) -> None:
    matcher = KnowledgeMatcher()
    candidate = knowledge(
        fixed_time,
        object_id="knw_0123456789abcdef0123456789abcdef",
        title="Context Engineering",
        body="Select relevant context.",
        keywords=["context"],
    )
    exact = knowledge(
        fixed_time,
        object_id="knw_abcdef0123456789abcdef0123456789",
        title="context engineering",
        body="Select relevant context.",
        keywords=["context"],
    )
    ambiguous = exact.model_copy(
        update={"body": "Context selection uses project and task metadata."}
    )

    assert matcher.recommend(candidate, [exact]).decision is CuratorDecision.MERGE
    assert matcher.recommend(candidate, [ambiguous]).decision is CuratorDecision.ASK_USER
    assert matcher.recommend(candidate, []).decision is CuratorDecision.PROMOTE
