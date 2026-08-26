from datetime import datetime, timedelta
from typing import Literal

import pytest
from pydantic import ValidationError

from core.domain.common import DomainObject, Provenance, Relation
from core.domain.ids import SourceId


class ExampleObject(DomainObject):
    id: SourceId
    status: Literal["active"] = "active"


def provenance() -> Provenance:
    return Provenance(actor="user", reason="test fixture")


def test_domain_object_requires_positive_version_and_forbids_extra_fields(
    fixed_time: datetime,
) -> None:
    with pytest.raises(ValidationError):
        ExampleObject(
            id="src_0123456789abcdef0123456789abcdef",
            version=0,
            created_at=fixed_time,
            updated_at=fixed_time,
            provenance=provenance(),
        )

    with pytest.raises(ValidationError):
        ExampleObject(
            id="src_0123456789abcdef0123456789abcdef",
            created_at=fixed_time,
            updated_at=fixed_time,
            provenance=provenance(),
            unexpected=True,
        )


def test_domain_object_is_immutable(fixed_time: datetime) -> None:
    item = ExampleObject(
        id="src_0123456789abcdef0123456789abcdef",
        created_at=fixed_time,
        updated_at=fixed_time,
        provenance=provenance(),
    )

    with pytest.raises(ValidationError):
        item.version = 2


def test_domain_object_requires_utc_aware_ordered_timestamps(
    fixed_time: datetime,
) -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        ExampleObject(
            id="src_0123456789abcdef0123456789abcdef",
            created_at=fixed_time.replace(tzinfo=None),
            updated_at=fixed_time,
            provenance=provenance(),
        )

    with pytest.raises(ValidationError, match="updated_at"):
        ExampleObject(
            id="src_0123456789abcdef0123456789abcdef",
            created_at=fixed_time,
            updated_at=fixed_time - timedelta(seconds=1),
            provenance=provenance(),
        )


def test_provenance_requires_actor_and_reason() -> None:
    with pytest.raises(ValidationError):
        Provenance(actor="", reason="recorded")

    with pytest.raises(ValidationError):
        Provenance(actor="user", reason="")


def test_relation_validates_typed_target() -> None:
    relation = Relation(
        type="supports",
        target="knw_0123456789abcdef0123456789abcdef",
    )

    assert relation.target.startswith("knw_")

    with pytest.raises(ValidationError):
        Relation(type="supports", target="untyped-id")
