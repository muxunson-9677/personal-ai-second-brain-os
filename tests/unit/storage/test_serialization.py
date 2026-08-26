from datetime import datetime

from adapters.storage.serialization import deserialize_model, semantic_hash, serialize_model
from core.domain.common import Provenance
from core.domain.source import Source, SourceStatus, SourceType


def make_source(fixed_time: datetime, *, title: str = "中文资料") -> Source:
    return Source(
        id="src_0123456789abcdef0123456789abcdef",
        type=SourceType.ARTICLE,
        title=title,
        local_path="brain/01_raw/articles/hash/article.md",
        ingested_at=fixed_time,
        content_hash="a" * 64,
        mime_type="text/markdown",
        status=SourceStatus.ACTIVE,
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=Provenance(actor="user", reason="ingest"),
    )


def test_yaml_serialization_is_stable_utf8_and_round_trips(
    fixed_time: datetime,
) -> None:
    source = make_source(fixed_time)

    first = serialize_model(source)
    second = serialize_model(source)
    restored = deserialize_model(first, Source)

    assert first == second
    assert "中文资料" in first
    assert restored == source


def test_semantic_hash_is_stable_and_changes_with_content(
    fixed_time: datetime,
) -> None:
    source = make_source(fixed_time)

    assert semantic_hash(source) == semantic_hash(source.model_copy())
    assert semantic_hash(source) != semantic_hash(
        make_source(fixed_time, title="Different")
    )
