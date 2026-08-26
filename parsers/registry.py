from collections.abc import Iterable

from core.ports.ingestion import DocumentParser


class ParserNotFoundError(LookupError):
    pass


class ParserRegistry:
    def __init__(self, parsers: Iterable[DocumentParser]) -> None:
        self.parsers = list(parsers)

    def select(self, mime_type: str, suffix: str) -> DocumentParser:
        for parser in self.parsers:
            if parser.supports(mime_type, suffix):
                return parser
        raise ParserNotFoundError(
            f"No parser configured for mime_type={mime_type!r}, suffix={suffix!r}"
        )
