from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from core.ports.ingestion import ParsedDocument


class PDFParser:
    def supports(self, mime_type: str, suffix: str) -> bool:
        return mime_type == "application/pdf" or suffix.lower() == ".pdf"

    def parse(self, content: bytes, *, source_name: str) -> ParsedDocument:
        reader = PdfReader(BytesIO(content))
        text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
        metadata_title = reader.metadata.title if reader.metadata else None
        return ParsedDocument(
            title=metadata_title or Path(source_name).stem or "Untitled PDF",
            text=text,
            mime_type="application/pdf",
            metadata={"page_count": len(reader.pages)},
        )
