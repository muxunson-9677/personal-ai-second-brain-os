from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Generic, TypeVar
from uuid import uuid4

from filelock import FileLock
from core.domain.audit import AuditAction, AuditEvent, AuditOutcome
from core.domain.common import DomainObject, Provenance, utc_now
from core.domain.ids import new_id
from core.ports.repositories import AuditRepository

from .atomic import atomic_write_text
from .layout import CanonicalLayout
from .locking import canonical_lock
from .serialization import deserialize_model, semantic_hash, serialize_model

ModelT = TypeVar("ModelT", bound=DomainObject)


class CanonicalRepositoryError(RuntimeError):
    pass


class ObjectAlreadyExistsError(CanonicalRepositoryError):
    pass


class ObjectNotFoundError(CanonicalRepositoryError):
    pass


class DuplicateCanonicalIdError(CanonicalRepositoryError):
    pass


class VersionConflictError(CanonicalRepositoryError):
    pass


class CanonicalPathChangeError(CanonicalRepositoryError):
    pass


class AuditFailureError(CanonicalRepositoryError):
    pass


def _object_type(model_type: type[DomainObject]) -> str:
    name = re.sub(r"(?<!^)(?=[A-Z])", "_", model_type.__name__).lower()
    return "rule" if name == "prevention_rule" else name


class YamlFileRepository(Generic[ModelT]):
    def __init__(
        self,
        model_type: type[ModelT],
        layout: CanonicalLayout,
        audit_repository: AuditRepository,
        *,
        clock: Callable[[], datetime] = utc_now,
        mutation_lock: FileLock | None = None,
    ) -> None:
        self.model_type = model_type
        self.layout = layout
        self.audit_repository = audit_repository
        self.clock = clock
        self._lock = mutation_lock or canonical_lock(layout.brain_root)

    @property
    def mutation_lock(self) -> FileLock:
        return self._lock

    def create(
        self,
        item: ModelT,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> ModelT:
        with self._lock:
            return self._create_unlocked(
                item,
                actor=actor,
                reason=reason,
                correlation_id=correlation_id,
            )

    def _create_unlocked(
        self,
        item: ModelT,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> ModelT:
        if item.version != 1:
            raise VersionConflictError("new canonical object must start at version 1")
        try:
            self.get(item.id)
        except ObjectNotFoundError:
            pass
        else:
            raise ObjectAlreadyExistsError(f"canonical object already exists: {item.id}")

        current_path = self.layout.canonical_path(item)
        history_path = self.layout.history_path(item.id, item.version)
        if current_path.exists() or history_path.exists():
            raise ObjectAlreadyExistsError(f"canonical object already exists: {item.id}")

        payload = serialize_model(item)
        history_written = False
        current_written = False
        try:
            atomic_write_text(history_path, payload)
            history_written = True
            atomic_write_text(current_path, payload)
            current_written = True
            self.audit_repository.append(
                self._audit_event(
                    item=item,
                    action=AuditAction.CREATE,
                    actor=actor,
                    reason=reason,
                    correlation_id=correlation_id,
                    before=None,
                    event_time=self.clock(),
                )
            )
        except Exception as error:
            if current_written and current_path.exists():
                current_path.unlink()
            if history_written and history_path.exists():
                history_path.unlink()
            if isinstance(error, OSError) and current_written:
                raise AuditFailureError(f"audit append failed for {item.id}") from error
            raise
        return item

    def get(self, object_id: str) -> ModelT:
        matches = [item for item in self.list() if item.id == object_id]
        if not matches:
            raise ObjectNotFoundError(f"canonical object not found: {object_id}")
        if len(matches) > 1:
            raise DuplicateCanonicalIdError(f"duplicate canonical ID: {object_id}")
        return matches[0]

    def list(self) -> list[ModelT]:
        items = [self._read(path) for path in self.layout.candidate_paths(self.model_type)]
        seen: set[str] = set()
        for item in items:
            if item.id in seen:
                raise DuplicateCanonicalIdError(f"duplicate canonical ID: {item.id}")
            seen.add(item.id)
        return sorted(items, key=lambda item: item.id)

    def update(
        self,
        item: ModelT,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> ModelT:
        with self._lock:
            return self._update_unlocked(
                item,
                actor=actor,
                reason=reason,
                correlation_id=correlation_id,
            )

    def _update_unlocked(
        self,
        item: ModelT,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> ModelT:
        current = self.get(item.id)
        if item.version != current.version + 1:
            raise VersionConflictError(
                f"expected version {current.version + 1}, got {item.version}"
            )
        if item.created_at != current.created_at:
            raise VersionConflictError("created_at is immutable")
        return self._persist_update(
            current,
            item,
            action=AuditAction.UPDATE,
            actor=actor,
            reason=reason,
            correlation_id=correlation_id,
            event_time=self.clock(),
        )

    def history(self, object_id: str) -> list[ModelT]:
        directory = self.layout.history_path(object_id, 1).parent
        if not directory.exists():
            raise ObjectNotFoundError(f"history not found: {object_id}")
        versioned_paths = sorted(
            directory.glob("*.yaml"), key=lambda path: int(path.stem)
        )
        return [self._read(path) for path in versioned_paths]

    def restore(
        self,
        object_id: str,
        version: int,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> ModelT:
        with self._lock:
            return self._restore_unlocked(
                object_id,
                version,
                actor=actor,
                reason=reason,
                correlation_id=correlation_id,
            )

    def _restore_unlocked(
        self,
        object_id: str,
        version: int,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> ModelT:
        current = self.get(object_id)
        target_path = self.layout.history_path(object_id, version)
        if not target_path.exists():
            raise ObjectNotFoundError(f"history version not found: {object_id}@{version}")
        target = self._read(target_path)
        operation_time = self.clock()
        restored_data = target.model_dump(mode="python")
        restored_data.update(
            {
                "version": current.version + 1,
                "created_at": current.created_at,
                "updated_at": operation_time,
                "provenance": Provenance(
                    actor=actor,
                    source_ids=target.provenance.source_ids,
                    reason=reason,
                ),
            }
        )
        restored = self.model_type.model_validate(restored_data)
        return self._persist_update(
            current,
            restored,
            action=AuditAction.ROLLBACK,
            actor=actor,
            reason=reason,
            correlation_id=correlation_id,
            event_time=operation_time,
        )

    def _persist_update(
        self,
        current: ModelT,
        item: ModelT,
        *,
        action: AuditAction,
        actor: str,
        reason: str,
        correlation_id: str | None,
        event_time: datetime,
    ) -> ModelT:
        current_path = self._path_for_id(current.id)
        new_path = self.layout.canonical_path(item)
        if new_path != current_path:
            raise CanonicalPathChangeError(
                "fields that determine canonical path cannot change in a normal update"
            )
        history_path = self.layout.history_path(item.id, item.version)
        if history_path.exists():
            raise VersionConflictError(f"history version already exists: {item.version}")

        previous_payload = current_path.read_text(encoding="utf-8")
        new_payload = serialize_model(item)
        history_written = False
        current_replaced = False
        try:
            atomic_write_text(history_path, new_payload)
            history_written = True
            atomic_write_text(current_path, new_payload)
            current_replaced = True
            self.audit_repository.append(
                self._audit_event(
                    item=item,
                    action=action,
                    actor=actor,
                    reason=reason,
                    correlation_id=correlation_id,
                    before=current,
                    event_time=event_time,
                )
            )
        except Exception as error:
            if current_replaced:
                atomic_write_text(current_path, previous_payload)
            if history_written and history_path.exists():
                history_path.unlink()
            if isinstance(error, OSError) and current_replaced:
                raise AuditFailureError(f"audit append failed for {item.id}") from error
            raise
        return item

    def _path_for_id(self, object_id: str) -> Path:
        matches: list[Path] = []
        for path in self.layout.candidate_paths(self.model_type):
            if self._read(path).id == object_id:
                matches.append(path)
        if not matches:
            raise ObjectNotFoundError(f"canonical object not found: {object_id}")
        if len(matches) > 1:
            raise DuplicateCanonicalIdError(f"duplicate canonical ID: {object_id}")
        return matches[0]

    def _read(self, path: Path) -> ModelT:
        return deserialize_model(path.read_text(encoding="utf-8"), self.model_type)

    def _audit_event(
        self,
        *,
        item: ModelT,
        action: AuditAction,
        actor: str,
        reason: str,
        correlation_id: str | None,
        before: ModelT | None,
        event_time: datetime,
    ) -> AuditEvent:
        return AuditEvent(
            id=new_id("audit"),
            actor=actor,
            action=action,
            object_type=_object_type(self.model_type),
            object_id=item.id,
            reason=reason,
            source_ids=item.provenance.source_ids,
            before_version=before.version if before else None,
            after_version=item.version,
            before_hash=semantic_hash(before) if before else None,
            after_hash=semantic_hash(item),
            outcome=AuditOutcome.SUCCEEDED,
            correlation_id=correlation_id or f"corr-{uuid4().hex}",
            status="recorded",
            created_at=event_time,
            updated_at=event_time,
            provenance=Provenance(
                actor=actor,
                source_ids=item.provenance.source_ids,
                reason=reason,
            ),
        )
