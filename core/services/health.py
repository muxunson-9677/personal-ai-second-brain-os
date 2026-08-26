from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Mapping
from typing import Any

from core.domain.audit import AuditAction, AuditOutcome
from core.domain.common import DomainObject
from core.domain.experience import Experience, ExperienceType
from core.domain.health import (
    HealthIssue,
    HealthReport,
    HealthSeverity,
    HealthStatus,
)
from core.domain.ids import ID_PREFIXES
from core.domain.source import Source
from core.ports.health import HealthProbe
from core.ports.index import IndexProjection
from core.ports.repositories import AuditRepository

_ID_PATTERN = re.compile(
    rf"^(?:{'|'.join(sorted(ID_PREFIXES, key=len, reverse=True))})_[0-9a-f]{{32}}$"
)


class HealthService:
    def __init__(
        self,
        *,
        repositories: Mapping[str, Any],
        index: IndexProjection,
        probe: HealthProbe,
        audit_repository: AuditRepository,
        initial_issues: list[HealthIssue] | None = None,
    ) -> None:
        self.repositories = repositories
        self.index = index
        self.probe = probe
        self.audit_repository = audit_repository
        self.initial_issues = list(initial_issues or [])

    def report(self) -> HealthReport:
        issues: list[HealthIssue] = list(self.initial_issues)
        items: list[DomainObject] = []
        for name, repository in self.repositories.items():
            try:
                items.extend(repository.list())
            except Exception as error:
                issues.append(
                    HealthIssue(
                        kind="canonical_read_error",
                        severity=HealthSeverity.ERROR,
                        detail=f"{name} collection cannot be read: {type(error).__name__}",
                    )
                )

        snapshot = self.probe.scan()
        issues.extend(
            HealthIssue(
                kind="duplicate_id",
                severity=HealthSeverity.ERROR,
                object_id=identifier,
                detail="canonical ID appears in more than one current file",
            )
            for identifier in snapshot.duplicate_ids
        )
        issues.extend(
            HealthIssue(
                kind="knowledge_without_source",
                severity=HealthSeverity.ERROR,
                object_id=identifier,
                detail="Knowledge has no Source reference",
            )
            for identifier in snapshot.knowledge_without_source_ids
        )
        issues.extend(
            HealthIssue(
                kind="canonical_read_error",
                severity=HealthSeverity.ERROR,
                path=path,
                detail="canonical YAML cannot be decoded",
            )
            for path in snapshot.malformed_paths
        )
        issues.extend(
            HealthIssue(
                kind="history_inconsistency",
                severity=HealthSeverity.ERROR,
                path=path,
                detail="History file name is not a canonical positive integer version",
            )
            for path in snapshot.invalid_history_paths
        )
        if snapshot.staging_candidate_ids:
            issues.append(
                HealthIssue(
                    kind="staging_backlog",
                    severity=HealthSeverity.WARNING,
                    detail=(
                        f"{len(snapshot.staging_candidate_ids)} candidate(s) await explicit curation"
                    ),
                )
            )

        reflected_experiences = set(snapshot.reflection_experience_ids)
        issues.extend(
            HealthIssue(
                kind="missing_reflection",
                severity=HealthSeverity.ERROR,
                object_id=item.id,
                detail="Success Experience has no durable reflection record",
            )
            for item in items
            if isinstance(item, Experience)
            and item.type is ExperienceType.SUCCESS
            and item.id not in reflected_experiences
        )

        for item in items:
            if isinstance(item, Source):
                digest = self.probe.raw_digest(item)
                if digest is None:
                    issues.append(
                        HealthIssue(
                            kind="missing_raw",
                            severity=HealthSeverity.ERROR,
                            object_id=item.id,
                            path=item.local_path,
                            detail="Source manifest points to a missing Raw artifact",
                        )
                    )
                elif digest != item.content_hash:
                    issues.append(
                        HealthIssue(
                            kind="raw_hash_mismatch",
                            severity=HealthSeverity.ERROR,
                            object_id=item.id,
                            path=item.local_path,
                            detail="Raw artifact digest does not match Source manifest",
                        )
                    )

        try:
            audit_events = self.audit_repository.query()
        except Exception as error:
            issues.append(
                HealthIssue(
                    kind="audit_inconsistency",
                    severity=HealthSeverity.ERROR,
                    detail=f"audit log cannot be read: {type(error).__name__}",
                )
            )
        else:
            incomplete_successful_events = [
                event
                for event in audit_events
                if event.outcome is AuditOutcome.SUCCEEDED
                and (event.after_version is None or event.after_hash is None)
            ]
            issues.extend(
                HealthIssue(
                    kind="audit_inconsistency",
                    severity=HealthSeverity.ERROR,
                    object_id=event.object_id,
                    detail=(
                        f"successful Audit {event.id} lacks after_version or after_hash"
                    ),
                )
                for event in incomplete_successful_events
            )
            successful_events = [
                event
                for event in audit_events
                if event.outcome is AuditOutcome.SUCCEEDED
                and event.after_version is not None
                and event.after_hash is not None
            ]
            events_by_object: dict[str, list[Any]] = defaultdict(list)
            for event in successful_events:
                events_by_object[event.object_id].append(event)
            current_by_id = {item.id: item for item in items}
            object_ids = {
                *current_by_id,
                *events_by_object,
                *snapshot.history_versions,
            }
            for object_id in sorted(object_ids):
                object_events = sorted(
                    events_by_object.get(object_id, []),
                    key=lambda event: event.after_version,
                )
                events_by_version: dict[int, list[Any]] = defaultdict(list)
                for event in object_events:
                    events_by_version[event.after_version].append(event)
                audit_versions = set(events_by_version)
                history_version_list = snapshot.history_versions.get(object_id, [])
                history_versions = set(history_version_list)
                current = current_by_id.get(object_id)
                terminal_version = (
                    current.version
                    if current is not None
                    else max(audit_versions | history_versions, default=0)
                )
                expected_versions = set(range(1, terminal_version + 1))

                if audit_versions != expected_versions or any(
                    len(events) != 1 for events in events_by_version.values()
                ):
                    issues.append(
                        HealthIssue(
                            kind="audit_inconsistency",
                            severity=HealthSeverity.ERROR,
                            object_id=object_id,
                            detail=(
                                "successful Audit versions must be unique and contiguous from "
                                f"1 through {terminal_version}"
                            ),
                        )
                    )
                if (
                    len(history_version_list) != len(history_versions)
                    or history_versions != expected_versions
                    or history_versions != audit_versions
                ):
                    issues.append(
                        HealthIssue(
                            kind="history_inconsistency",
                            severity=HealthSeverity.ERROR,
                            object_id=object_id,
                            detail="History and successful Audit version inventories differ",
                        )
                    )

                previous = None
                for version in sorted(events_by_version):
                    version_events = events_by_version[version]
                    if len(version_events) != 1:
                        continue
                    event = version_events[0]
                    if version == 1:
                        chain_valid = (
                            event.action is AuditAction.CREATE
                            and event.before_version is None
                            and event.before_hash is None
                        )
                    else:
                        chain_valid = (
                            event.action is not AuditAction.CREATE
                            and previous is not None
                            and event.before_version == version - 1
                            and event.before_hash == previous.after_hash
                        )
                    if not chain_valid:
                        issues.append(
                            HealthIssue(
                                kind="audit_inconsistency",
                                severity=HealthSeverity.ERROR,
                                object_id=object_id,
                                detail=f"Audit version {version} does not continue the hash chain",
                            )
                        )
                    history_digest = self.probe.history_digest(object_id, version)
                    if history_digest != event.after_hash:
                        issues.append(
                            HealthIssue(
                                kind="history_inconsistency",
                                severity=HealthSeverity.ERROR,
                                object_id=object_id,
                                detail=(
                                    f"history version {version} is missing or does not match Audit"
                                ),
                            )
                        )
                    previous = event

                latest_events = events_by_version.get(terminal_version, [])
                latest = latest_events[0] if len(latest_events) == 1 else None
                if current is None:
                    if latest is not None and latest.action is not AuditAction.ARCHIVE:
                        issues.append(
                            HealthIssue(
                                kind="missing_canonical",
                                severity=HealthSeverity.ERROR,
                                object_id=object_id,
                                detail="successful latest Audit has no current canonical object",
                            )
                        )
                else:
                    expected_hash = self._semantic_hash(current)
                    if latest is None or latest.after_hash != expected_hash:
                        issues.append(
                            HealthIssue(
                                kind="audit_inconsistency",
                                severity=HealthSeverity.ERROR,
                                object_id=object_id,
                                detail="latest Audit version/hash does not match canonical object",
                            )
                        )

        identifiers = {
            *(item.id for item in items),
            *snapshot.staging_candidate_ids,
        }
        for item in items:
            for target in self._linked_ids(item):
                if target not in identifiers:
                    issues.append(
                        HealthIssue(
                            kind="broken_relation",
                            severity=HealthSeverity.ERROR,
                            object_id=item.id,
                            detail=f"referenced object is missing: {target}",
                        )
                    )

        try:
            index_issues = self.index.check_consistency(items)
        except Exception as error:
            issues.append(
                HealthIssue(
                    kind="index_inconsistency",
                    severity=HealthSeverity.ERROR,
                    detail=f"index check failed: {type(error).__name__}",
                )
            )
        else:
            issues.extend(
                HealthIssue(
                    kind="index_inconsistency",
                    severity=HealthSeverity.ERROR,
                    object_id=issue.object_id,
                    detail=f"{issue.kind.value}: {issue.detail}",
                )
                for issue in index_issues
            )

        unique = {
            (issue.kind, issue.object_id, issue.path, issue.detail): issue
            for issue in issues
        }
        ordered = sorted(
            unique.values(),
            key=lambda issue: (
                issue.kind,
                issue.object_id or "",
                issue.path or "",
                issue.detail,
            ),
        )
        return HealthReport(
            status=HealthStatus.DEGRADED if ordered else HealthStatus.HEALTHY,
            issues=ordered,
            counts={
                "canonical_objects": len(items),
                "staging_candidates": len(snapshot.staging_candidate_ids),
                "issues": len(ordered),
            },
        )

    @staticmethod
    def _linked_ids(item: DomainObject) -> set[str]:
        linked: set[str] = set()

        def visit(value: Any, *, root_id: bool = False) -> None:
            if isinstance(value, dict):
                for key, child in value.items():
                    visit(child, root_id=root_id and key == "id")
            elif isinstance(value, list):
                for child in value:
                    visit(child)
            elif isinstance(value, str) and not root_id and _ID_PATTERN.fullmatch(value):
                linked.add(value)

        data = item.model_dump(mode="json")
        for key, value in data.items():
            visit(value, root_id=key == "id")
        linked.discard(item.id)
        return linked

    @staticmethod
    def _semantic_hash(item: DomainObject) -> str:
        payload = json.dumps(
            item.model_dump(mode="json"),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()
