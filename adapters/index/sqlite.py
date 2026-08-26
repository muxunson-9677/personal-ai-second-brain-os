from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from sqlalchemy import (
    Column,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    select,
)
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.engine import Connection, Engine, URL

from adapters.storage.serialization import semantic_hash
from core.domain.common import DomainObject
from core.domain.ids import ID_PREFIXES
from core.ports.index import IndexIssue, IndexIssueKind, SearchHit

_ID_PATTERN = re.compile(
    rf"^(?:{'|'.join(sorted(ID_PREFIXES, key=len, reverse=True))})_[0-9a-f]{{32}}$"
)


def _object_type(item: DomainObject) -> str:
    name = re.sub(r"(?<!^)(?=[A-Z])", "_", type(item).__name__).lower()
    return "rule" if name == "prevention_rule" else name


def _enum_value(value: Any) -> str:
    return str(value.value) if isinstance(value, Enum) else str(value)


class SQLiteProjection:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        database_path.parent.mkdir(parents=True, exist_ok=True)
        self.metadata = MetaData()
        self.object_index = Table(
            "object_index",
            self.metadata,
            Column("object_id", String, primary_key=True),
            Column("object_type", String, nullable=False, index=True),
            Column("version", Integer, nullable=False),
            Column("title", Text, nullable=False),
            Column("body", Text, nullable=False),
            Column("keywords", Text, nullable=False),
            Column("status", String, nullable=False),
            Column("project_id", String, nullable=True, index=True),
            Column("content_hash", String(64), nullable=False),
            Column("updated_at", String, nullable=False),
        )
        self.relation_index = Table(
            "relation_index",
            self.metadata,
            Column("from_id", String, primary_key=True),
            Column("to_id", String, primary_key=True),
            Column("relation_type", String, primary_key=True),
        )
        self.engine = self._create_engine(database_path)
        self._create_schema()

    @staticmethod
    def _create_engine(database_path: Path) -> Engine:
        url = URL.create("sqlite+pysqlite", database=str(database_path))
        return create_engine(url, future=True)

    def _create_schema(self) -> None:
        self.metadata.create_all(self.engine)
        with self.engine.begin() as connection:
            connection.exec_driver_sql(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS object_fts
                USING fts5(
                    object_id UNINDEXED,
                    title,
                    body,
                    keywords,
                    tokenize = 'trigram'
                )
                """
            )

    def close(self) -> None:
        self.engine.dispose()

    def project(self, item: DomainObject) -> None:
        with self.engine.begin() as connection:
            self._project(connection, item)

    def remove(self, object_id: str) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                delete(self.relation_index).where(
                    (self.relation_index.c.from_id == object_id)
                    | (self.relation_index.c.to_id == object_id)
                )
            )
            connection.execute(
                delete(self.object_index).where(
                    self.object_index.c.object_id == object_id
                )
            )
            connection.exec_driver_sql(
                "DELETE FROM object_fts WHERE object_id = ?", (object_id,)
            )

    def rebuild(self, items: Iterable[DomainObject]) -> None:
        canonical_items = list(items)
        with self.engine.begin() as connection:
            connection.execute(delete(self.relation_index))
            connection.execute(delete(self.object_index))
            connection.exec_driver_sql("DELETE FROM object_fts")
            for item in canonical_items:
                self._project(connection, item)

    def snapshot(self) -> list[dict[str, Any]]:
        statement = select(
            self.object_index.c.object_id,
            self.object_index.c.object_type,
            self.object_index.c.version,
            self.object_index.c.content_hash,
        ).order_by(self.object_index.c.object_id)
        with self.engine.connect() as connection:
            return [dict(row._mapping) for row in connection.execute(statement)]

    def search(
        self,
        query: str,
        *,
        limit: int = 20,
        object_types: set[str] | None = None,
        project_id: str | None = None,
    ) -> list[SearchHit]:
        if not query.strip():
            raise ValueError("search query cannot be empty")
        if limit < 1 or limit > 100:
            raise ValueError("search limit must be between 1 and 100")
        if object_types is not None and not object_types:
            return []

        fts_query = " AND ".join(
            f'"{token.replace(chr(34), chr(34) * 2)}"'
            for token in query.split()
        )
        clauses = ["object_fts MATCH ?"]
        parameters: list[Any] = [fts_query]
        if object_types is not None:
            ordered_types = sorted(object_types)
            placeholders = ", ".join("?" for _ in ordered_types)
            clauses.append(f"oi.object_type IN ({placeholders})")
            parameters.extend(ordered_types)
        if project_id is not None:
            clauses.append("oi.project_id = ?")
            parameters.append(project_id)
        parameters.append(limit)
        sql = f"""
            SELECT
                oi.object_id,
                oi.object_type,
                oi.version,
                oi.title,
                snippet(object_fts, 2, '[', ']', '…', 12) AS snippet,
                bm25(object_fts) AS rank,
                oi.project_id,
                oi.updated_at
            FROM object_fts
            JOIN object_index AS oi ON oi.object_id = object_fts.object_id
            WHERE {' AND '.join(clauses)}
            ORDER BY rank ASC, oi.updated_at DESC, oi.object_id ASC
            LIMIT ?
        """
        with self.engine.connect() as connection:
            rows = connection.exec_driver_sql(sql, tuple(parameters))
            return [
                SearchHit(
                    object_id=row.object_id,
                    object_type=row.object_type,
                    version=row.version,
                    title=row.title,
                    snippet=row.snippet,
                    score=float(row.rank),
                    project_id=row.project_id,
                    updated_at=datetime.fromisoformat(row.updated_at),
                )
                for row in rows
            ]

    def check_consistency(
        self, items: Iterable[DomainObject]
    ) -> list[IndexIssue]:
        canonical = {item.id: item for item in items}
        with self.engine.connect() as connection:
            rows = {
                row.object_id: row
                for row in connection.execute(select(self.object_index))
            }
            fts_ids = {
                row[0]
                for row in connection.exec_driver_sql(
                    "SELECT object_id FROM object_fts"
                )
            }
        issues: list[IndexIssue] = []
        for object_id, item in canonical.items():
            row = rows.get(object_id)
            if row is None:
                issues.append(
                    IndexIssue(
                        kind=IndexIssueKind.MISSING,
                        object_id=object_id,
                        detail="canonical object is missing from object_index",
                    )
                )
                continue
            if row.version != item.version or row.content_hash != semantic_hash(item):
                issues.append(
                    IndexIssue(
                        kind=IndexIssueKind.STALE,
                        object_id=object_id,
                        detail="projected version or hash differs from canonical object",
                    )
                )
            if object_id not in fts_ids:
                issues.append(
                    IndexIssue(
                        kind=IndexIssueKind.FTS_MISSING,
                        object_id=object_id,
                        detail="object_index row is missing from FTS5",
                    )
                )
        for object_id in rows.keys() - canonical.keys():
            issues.append(
                IndexIssue(
                    kind=IndexIssueKind.ORPHAN,
                    object_id=object_id,
                    detail="projection row has no canonical object",
                )
            )
        for object_id in fts_ids - rows.keys():
            issues.append(
                IndexIssue(
                    kind=IndexIssueKind.ORPHAN,
                    object_id=object_id,
                    detail="FTS5 row has no object_index row",
                )
            )
        return sorted(issues, key=lambda issue: (issue.object_id, issue.kind.value))

    def _project(self, connection: Connection, item: DomainObject) -> None:
        title, body, keywords = self._text_fields(item)
        status = _enum_value(item.status)
        project_id = getattr(item, "project_id", None)
        values = {
            "object_id": item.id,
            "object_type": _object_type(item),
            "version": item.version,
            "title": title,
            "body": body,
            "keywords": keywords,
            "status": status,
            "project_id": project_id,
            "content_hash": semantic_hash(item),
            "updated_at": item.updated_at.isoformat(),
        }
        statement = insert(self.object_index).values(**values)
        statement = statement.on_conflict_do_update(
            index_elements=[self.object_index.c.object_id],
            set_={key: value for key, value in values.items() if key != "object_id"},
        )
        connection.execute(statement)
        connection.execute(
            delete(self.relation_index).where(
                self.relation_index.c.from_id == item.id
            )
        )
        for target_id, relation_type in self._linked_ids(item):
            connection.execute(
                insert(self.relation_index).values(
                    from_id=item.id,
                    to_id=target_id,
                    relation_type=relation_type,
                )
            )
        connection.exec_driver_sql(
            "DELETE FROM object_fts WHERE object_id = ?", (item.id,)
        )
        connection.exec_driver_sql(
            "INSERT INTO object_fts(object_id, title, body, keywords) VALUES (?, ?, ?, ?)",
            (item.id, title, body, keywords),
        )

    @staticmethod
    def _text_fields(item: DomainObject) -> tuple[str, str, str]:
        data = item.model_dump(mode="json")
        title = next(
            (
                str(data[field])
                for field in ("title", "name", "question", "request", "kind")
                if data.get(field)
            ),
            item.id,
        )
        body_parts = [
            str(data[field])
            for field in (
                "summary",
                "body",
                "description",
                "context",
                "expected",
                "actual",
                "decision",
                "rule",
                "purpose",
                "goal",
                "current_state",
                "request",
                "resolution",
            )
            if data.get(field)
        ]
        keyword_values: list[str] = []
        for field in ("keywords", "domains", "task_type", "type"):
            value = data.get(field)
            if isinstance(value, list):
                keyword_values.extend(str(part) for part in value)
            elif value:
                keyword_values.append(str(value))
        return title, "\n".join(body_parts), " ".join(keyword_values)

    @staticmethod
    def _linked_ids(item: DomainObject) -> list[tuple[str, str]]:
        links: set[tuple[str, str]] = set()
        data = item.model_dump(mode="json")

        def visit(value: Any, path: str) -> None:
            if isinstance(value, dict):
                for key, child in value.items():
                    if path == "" and key == "id":
                        continue
                    visit(child, f"{path}.{key}" if path else key)
            elif isinstance(value, list):
                for child in value:
                    visit(child, path)
            elif isinstance(value, str) and _ID_PATTERN.fullmatch(value):
                if value != item.id:
                    links.add((value, path))

        visit(data, "")
        return sorted(links)
