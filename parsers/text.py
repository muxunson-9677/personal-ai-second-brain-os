import re
from pathlib import Path

from core.ports.ingestion import ParsedDocument


class TextParser:
    def supports(self, mime_type: str, suffix: str) -> bool:
        return mime_type == "text/plain" or suffix.lower() == ".txt"

    def parse(self, content: bytes, *, source_name: str) -> ParsedDocument:
        text = content.decode("utf-8-sig")
        return ParsedDocument(
            title=Path(source_name).stem or "Untitled",
            text=text,
            mime_type="text/plain",
            metadata={"line_count": len(text.splitlines())},
        )


class MarkdownParser:
    def supports(self, mime_type: str, suffix: str) -> bool:
        return mime_type in {"text/markdown", "text/x-markdown"} or suffix.lower() in {
            ".md",
            ".markdown",
        }

    def parse(self, content: bytes, *, source_name: str) -> ParsedDocument:
        text = content.decode("utf-8-sig")
        heading = re.search(r"^#\s+(.+?)\s*$", text, flags=re.MULTILINE)
        title = heading.group(1).strip() if heading else Path(source_name).stem
        return ParsedDocument(
            title=title or "Untitled",
            text=text,
            mime_type="text/markdown",
            metadata={"line_count": len(text.splitlines())},
        )
