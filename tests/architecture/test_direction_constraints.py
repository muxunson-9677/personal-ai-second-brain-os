from scripts.check_constraints import check_constraints


def test_constitutional_direction_constraints() -> None:
    assert check_constraints() == []
