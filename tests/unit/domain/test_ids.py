import re

import pytest
from pydantic import BaseModel, ValidationError

from core.domain.ids import SourceId, new_id


class SourceReference(BaseModel):
    source_id: SourceId


def test_new_id_uses_requested_prefix_and_lowercase_uuid() -> None:
    generated = new_id("src")

    assert re.fullmatch(r"src_[0-9a-f]{32}", generated)


def test_new_id_is_unique() -> None:
    assert new_id("knw") != new_id("knw")


def test_new_id_rejects_unsupported_prefix() -> None:
    with pytest.raises(ValueError, match="Unsupported ID prefix"):
        new_id("unknown")


def test_typed_id_rejects_another_object_prefix() -> None:
    with pytest.raises(ValidationError):
        SourceReference(source_id="knw_0123456789abcdef0123456789abcdef")


def test_typed_id_accepts_its_own_prefix() -> None:
    reference = SourceReference(
        source_id="src_0123456789abcdef0123456789abcdef"
    )

    assert reference.source_id.startswith("src_")
