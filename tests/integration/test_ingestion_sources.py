from pathlib import Path

import pytest
from pypdf import PdfWriter

from core.domain.source import SourceType
from core.ports.ingestion import URLFetchResult
from core.services.ingestion import URLFetcherNotConfiguredError
from parsers.pdf import PDFParser
from tests.integration.test_ingestion_service import build_service


def test_folder_and_git_repository_capture_deterministic_structure_and_readme(
    tmp_path: Path, fixed_time
) -> None:
    service, sources, _, _, _ = build_service(tmp_path, fixed_time)
    folder = tmp_path / "folder"
    folder.mkdir()
    (folder / "z.txt").write_text("last", encoding="utf-8")
    (folder / "a.txt").write_text("first", encoding="utf-8")

    folder_result = service.ingest_folder(folder)
    folder_source = sources.get(folder_result.source_id)
    folder_raw = service.raw_store.read(folder_source.local_path).decode("utf-8")

    assert folder_source.type is SourceType.FOLDER
    assert folder_raw.index("a.txt") < folder_raw.index("z.txt")
    assert "sha256" in folder_raw

    repository = tmp_path / "repository"
    (repository / ".git").mkdir(parents=True)
    (repository / ".git" / "config").write_text(
        '[remote "origin"]\nurl = https://example.invalid/repo.git\n',
        encoding="utf-8",
    )
    (repository / "README.md").write_text("# Repository\n\nPurpose.", encoding="utf-8")
    (repository / "src").mkdir()
    (repository / "src" / "main.py").write_text("print('ok')", encoding="utf-8")

    repository_result = service.ingest_repository(repository)
    repository_source = sources.get(repository_result.source_id)
    repository_raw = service.raw_store.read(repository_source.local_path).decode("utf-8")

    assert repository_source.type is SourceType.REPOSITORY
    assert "README.md" in repository_raw
    assert "Purpose." in repository_raw
    assert "https://example.invalid/repo.git" in repository_raw
    assert ".git/config" not in repository_raw


class FakeURLFetcher:
    def fetch(self, url: str) -> URLFetchResult:
        return URLFetchResult(
            content="# URL Article\n\nFetched through an injected port.".encode("utf-8"),
            original_name="article.md",
            mime_type="text/markdown",
            final_url="https://example.invalid/final",
        )


def test_url_ingestion_requires_explicit_fetcher_and_tracks_final_uri(
    tmp_path: Path, fixed_time
) -> None:
    service, sources, _, _, _ = build_service(tmp_path, fixed_time)

    with pytest.raises(URLFetcherNotConfiguredError):
        service.ingest_url("https://example.invalid/article")

    service.url_fetcher = FakeURLFetcher()
    result = service.ingest_url("https://example.invalid/article")
    source = sources.get(result.source_id)

    assert source.type is SourceType.URL
    assert source.source_uri == "https://example.invalid/final"
    assert source.acquisition.method == "url_fetcher"


def test_pdf_parser_and_ingestion_preserve_page_metadata_without_fake_text(
    tmp_path: Path, fixed_time
) -> None:
    pdf_path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.add_metadata({"/Title": "Blank Evidence"})
    with pdf_path.open("wb") as stream:
        writer.write(stream)
    content = pdf_path.read_bytes()

    parsed = PDFParser().parse(content, source_name=pdf_path.name)
    service, sources, _, staging, _ = build_service(tmp_path, fixed_time)
    result = service.ingest_file(pdf_path)
    source = sources.get(result.source_id)

    assert parsed.title == "Blank Evidence"
    assert parsed.metadata["page_count"] == 1
    assert parsed.text == ""
    assert source.type is SourceType.PDF
    assert result.candidate_ids == []
    assert staging.list() == []
