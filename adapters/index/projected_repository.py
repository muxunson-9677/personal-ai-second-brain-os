from __future__ import annotations

from contextlib import nullcontext
from typing import Generic, TypeVar

from core.domain.common import DomainObject
from core.ports.index import IndexProjection
from core.ports.repositories import Repository

ModelT = TypeVar("ModelT", bound=DomainObject)


class ProjectionUpdateError(RuntimeError):
    pass


class ProjectedRepository(Generic[ModelT]):
    def __init__(
        self, canonical: Repository[ModelT], projection: IndexProjection
    ) -> None:
        self.canonical = canonical
        self.projection = projection
        self.mutation_lock = getattr(canonical, "mutation_lock", None)

    def create(
        self,
        item: ModelT,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> ModelT:
        with self.mutation_lock or nullcontext():
            persisted = self.canonical.create(
                item,
                actor=actor,
                reason=reason,
                correlation_id=correlation_id,
            )
            self._project(persisted)
            return persisted

    def get(self, object_id: str) -> ModelT:
        return self.canonical.get(object_id)

    def list(self) -> list[ModelT]:
        return self.canonical.list()

    def update(
        self,
        item: ModelT,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> ModelT:
        with self.mutation_lock or nullcontext():
            persisted = self.canonical.update(
                item,
                actor=actor,
                reason=reason,
                correlation_id=correlation_id,
            )
            self._project(persisted)
            return persisted

    def history(self, object_id: str) -> list[ModelT]:
        return self.canonical.history(object_id)

    def restore(
        self,
        object_id: str,
        version: int,
        *,
        actor: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> ModelT:
        with self.mutation_lock or nullcontext():
            persisted = self.canonical.restore(
                object_id,
                version,
                actor=actor,
                reason=reason,
                correlation_id=correlation_id,
            )
            self._project(persisted)
            return persisted

    def _project(self, item: ModelT) -> None:
        try:
            self.projection.project(item)
        except Exception as error:
            raise ProjectionUpdateError(
                f"canonical object {item.id} was saved but projection update failed; rebuild required"
            ) from error
