from datetime import UTC, datetime

import pytest


@pytest.fixture
def fixed_time() -> datetime:
    return datetime(2026, 8, 26, 12, 0, tzinfo=UTC)
