from pathlib import Path

from application.composition import build_application


def test_composition_rebuilds_projection_and_restores_canonical_state(
    tmp_path: Path,
) -> None:
    article = tmp_path / "agent-memory.md"
    article.write_text(
        "# Agent Memory\n\nDurable memory uses canonical files and a rebuildable index.\n",
        encoding="utf-8",
    )
    first = build_application(tmp_path)
    project = first.create_project(
        name="Second Brain",
        goal="Reach V1",
        current_state="M9",
        constraints=["Files are canonical"],
        locked_items=["CONSTITUTION.md"],
        next_recommended_action="Build interfaces",
        actor="user",
    )
    ingestion = first.ingest(str(article), kind="file", promote=True)
    knowledge_id = ingestion["curation"][0]["knowledge_id"]
    assert first.search("canonical")[0]["object_id"] == knowledge_id
    first.projection.engine.dispose()
    (tmp_path / "data" / "brain.sqlite").unlink()

    restarted = build_application(tmp_path)

    assert restarted.continue_project(project.id)["goal"] == "Reach V1"
    assert restarted.search("canonical")[0]["object_id"] == knowledge_id
    assert restarted.repositories["knowledge"].get(knowledge_id).sources == [
        ingestion["source_id"]
    ]

