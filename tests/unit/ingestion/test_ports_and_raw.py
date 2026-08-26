from pathlib import Path

import pytest
from pydantic import ValidationError

from adapters.storage.raw import FileRawStore
from core.ports.ingestion import ParsedDocument
from parsers.pdf import PDFParser
from parsers.registry import ParserNotFoundError, ParserRegistry
from parsers.text import MarkdownParser, TextParser


def test_parsed_document_is_strict_and_traceable() -> None:
    document = ParsedDocument(
        title="Document",
        text="Body",
        mime_type="text/plain",
        metadata={"line_count": 1},
        keywords=["body"],
    )

    assert document.title == "Document"
    with pytest.raises(ValidationError):
        ParsedDocument(
            title="Document",
            text="Body",
            mime_type="text/plain",
            unexpected=True,
        )


def test_raw_store_fingerprints_and_deduplicates_content(tmp_path: Path) -> None:
    store = FileRawStore(tmp_path / "brain")

    first = store.capture(b"same bytes", original_name="first.md", category="documents")
    second = store.capture(b"same bytes", original_name="second.md", category="documents")

    assert first.content_hash == second.content_hash
    assert first.local_path == second.local_path
    assert store.read(first.local_path) == b"same bytes"
    assert len(list((tmp_path / "brain" / "01_raw" / "documents").rglob("*.*"))) == 1


def test_raw_store_deduplicates_same_bytes_across_ingestion_categories(
    tmp_path: Path,
) -> None:
    store = FileRawStore(tmp_path / "brain")

    document = store.capture(
        b"shared content", original_name="note.md", category="documents"
    )
    article = store.capture(
        b"shared content", original_name="article.md", category="articles"
    )

    assert article.local_path == document.local_path
    assert article.deduplicated is True
    assert len(list((tmp_path / "brain" / "01_raw").rglob("*.md"))) == 1


def test_raw_store_prevents_filename_and_category_traversal(tmp_path: Path) -> None:
    store = FileRawStore(tmp_path / "brain")

    artifact = store.capture(
        b"safe", original_name="../../secret.md", category="documents"
    )

    assert Path(artifact.local_path).name == "secret.md"
    assert Path(artifact.local_path).is_relative_to("brain/01_raw/documents")
    with pytest.raises(ValueError):
        store.capture(b"unsafe", original_name="x", category="../escape")


def test_parser_registry_selects_supported_parser_explicitly() -> None:
    registry = ParserRegistry([TextParser(), MarkdownParser(), PDFParser()])

    assert isinstance(registry.select("text/plain", ".txt"), TextParser)
    assert isinstance(registry.select("text/markdown", ".md"), MarkdownParser)
    assert isinstance(registry.select("application/pdf", ".pdf"), PDFParser)
    with pytest.raises(ParserNotFoundError):
        registry.select("application/octet-stream", ".bin")


def test_text_and_markdown_parsers_preserve_content_and_title() -> None:
    text = TextParser().parse(b"Plain body", source_name="note.txt")
    markdown = MarkdownParser().parse(
        "# 中文标题\n\n正文".encode("utf-8"), source_name="note.md"
    )

    assert text.title == "note"
    assert text.text == "Plain body"
    assert markdown.title == "中文标题"
    assert "正文" in markdown.text
