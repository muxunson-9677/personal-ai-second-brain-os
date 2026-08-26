from collections.abc import Callable
from datetime import datetime
from uuid import uuid4

from core.domain.capability import Capability, SOP
from core.domain.common import Provenance, utc_now
from core.domain.curation import CuratorDecision
from core.domain.experience import Experience, ExperienceType
from core.domain.ids import new_id
from core.domain.project import TaskStatus
from core.domain.reflection import (
    ReflectionCurationOutcome,
    ReflectionDisposition,
    ReflectionRecord,
    ReflectionStatus,
)
from core.ports.reflection import ReflectionStore
from core.ports.repositories import CapabilityRepository, SOPRepository, TaskRepository


class ReflectionService:
    def __init__(
        self,
        *,
        task_repository: TaskRepository,
        capability_repository: CapabilityRepository,
        sop_repository: SOPRepository,
        store: ReflectionStore,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.task_repository = task_repository
        self.capability_repository = capability_repository
        self.sop_repository = sop_repository
        self.store = store
        self.clock = clock

    def reflect_success(self, experience: Experience) -> ReflectionRecord:
        if experience.task_id is None or experience.project_id is None:
            raise ValueError("success reflection requires Task and Project links")
        task = self.task_repository.get(experience.task_id)
        evidence = list(experience.verification.evidence if experience.verification else [])
        verified = (
            task.status is TaskStatus.COMPLETED
            and task.evaluation.get("passed") is True
            and bool(evidence)
        )
        if verified:
            disposition = ReflectionDisposition.SOP_CANDIDATE
            candidate_kind = "sop"
            reason = (
                "real evaluated Task passed with explicit evidence; stage for curator review; "
                f"link evidence to {len(set(task.required_capability_ids))} required capability(s)"
            )
            status = ReflectionStatus.PENDING
            decision = None
            resolved_at = None
        else:
            disposition = ReflectionDisposition.NO_PROMOTION
            candidate_kind = None
            reason = "outcome is not a completed passing Task with evidence; no promotion"
            status = ReflectionStatus.RESOLVED
            decision = "no_promotion"
            resolved_at = self.clock()
        record = ReflectionRecord(
            id=f"reflection_{uuid4().hex}",
            experience_id=experience.id,
            task_id=experience.task_id,
            project_id=experience.project_id,
            disposition=disposition,
            candidate_kind=candidate_kind,
            title=experience.title,
            suggested_steps=list(experience.lessons) if verified else [],
            evidence=evidence,
            reason=reason,
            status=status,
            decision=decision,
            resolved_at=resolved_at,
            created_at=self.clock(),
        )
        self.store.put(record)
        return self._resume_capability_evidence(experience, record) if verified else record

    def resolve(
        self,
        record_id: str,
        decision: CuratorDecision,
        *,
        actor: str,
        reason: str,
    ) -> ReflectionCurationOutcome:
        if decision not in {CuratorDecision.PROMOTE, CuratorDecision.REJECT}:
            raise ValueError("reflection curation accepts only promote or reject")
        record = self.store.get(record_id)
        if record.status is not ReflectionStatus.PENDING:
            raise ValueError("reflection candidate is already resolved")
        if record.target_id is not None and decision is not CuratorDecision.PROMOTE:
            raise ValueError("partially promoted reflection can only resume promotion")
        if decision is CuratorDecision.PROMOTE:
            if record.target_id is None:
                data = record.model_dump(mode="python")
                data.update(target_id=new_id("sop"), reason=reason)
                record = ReflectionRecord.model_validate(data)
                self.store.save(record)
            return self._resume_promotion(record, actor=actor)
        return self._finish_resolution(
            record,
            decision=CuratorDecision.REJECT,
            target_id=None,
            reason=reason,
        )

    def recover_incomplete(self, experiences: list[Experience]) -> list[str]:
        records = self.store.list_all()
        by_experience = {record.experience_id: record for record in records}
        failures: list[str] = []
        for experience in experiences:
            if experience.type is not ExperienceType.SUCCESS:
                continue
            record = by_experience.get(experience.id)
            try:
                if record is None:
                    self.reflect_success(experience)
                elif record.disposition is ReflectionDisposition.SOP_CANDIDATE:
                    self._resume_capability_evidence(experience, record)
            except Exception:
                failures.append(experience.id)

        for record in self.store.list():
            if record.target_id is None:
                continue
            try:
                self._resume_promotion(record, actor="reflection-recovery")
            except Exception:
                failures.append(record.experience_id)
        return list(dict.fromkeys(failures))

    def recover_missing(self, experiences: list[Experience]) -> list[str]:
        return self.recover_incomplete(experiences)

    def _resume_capability_evidence(
        self, experience: Experience, record: ReflectionRecord
    ) -> ReflectionRecord:
        task = self.task_repository.get(record.task_id)
        for capability_id in dict.fromkeys(task.required_capability_ids):
            if capability_id in record.linked_capability_ids:
                continue
            capability = self.capability_repository.get(capability_id)
            if (
                experience.id not in capability.experience_ids
                or task.id not in capability.evidence
            ):
                data = capability.model_dump(mode="python")
                data.update(
                    version=capability.version + 1,
                    updated_at=self.clock(),
                    experience_ids=list(
                        dict.fromkeys([*capability.experience_ids, experience.id])
                    ),
                    evidence=list(dict.fromkeys([*capability.evidence, task.id])),
                    provenance=Provenance(
                        actor="reflection",
                        source_ids=[experience.id, task.id],
                        reason=(
                            "link verified success evidence without changing capability maturity"
                        ),
                    ),
                )
                self.capability_repository.update(
                    Capability.model_validate(data),
                    actor="reflection",
                    reason="link verified success evidence",
                )
            record = self._save_progress(
                record, "linked_capability_ids", capability_id
            )
        return record

    def _resume_promotion(
        self, record: ReflectionRecord, *, actor: str
    ) -> ReflectionCurationOutcome:
        if record.target_id is None:
            raise ValueError("promotion recovery requires a stable SOP target ID")
        sop = next(
            (item for item in self.sop_repository.list() if item.id == record.target_id),
            None,
        )
        if sop is None:
            now = self.clock()
            sop = SOP(
                id=record.target_id,
                name=record.title,
                purpose=record.reason,
                inputs=[],
                steps=record.suggested_steps,
                outputs=[],
                success_criteria=[
                    "Task evaluation remains passing with explicit evidence"
                ],
                evidence=[record.experience_id, record.task_id],
                status="active",
                created_at=now,
                updated_at=now,
                provenance=Provenance(
                    actor=actor,
                    source_ids=[record.experience_id, record.task_id],
                    reason=record.reason,
                ),
            )
            self.sop_repository.create(
                sop, actor=actor, reason="promote approved reflection to SOP"
            )

        task = self.task_repository.get(record.task_id)
        for capability_id in dict.fromkeys(task.required_capability_ids):
            if capability_id in record.sop_linked_capability_ids:
                continue
            capability = self.capability_repository.get(capability_id)
            if record.target_id not in capability.sop_ids:
                data = capability.model_dump(mode="python")
                data.update(
                    version=capability.version + 1,
                    updated_at=self.clock(),
                    sop_ids=list(dict.fromkeys([*capability.sop_ids, record.target_id])),
                    provenance=Provenance(
                        actor=actor,
                        source_ids=[record.target_id, task.id],
                        reason="link approved SOP without changing capability maturity",
                    ),
                )
                self.capability_repository.update(
                    Capability.model_validate(data),
                    actor=actor,
                    reason="link approved reflection SOP",
                )
            record = self._save_progress(
                record, "sop_linked_capability_ids", capability_id
            )
        return self._finish_resolution(
            record,
            decision=CuratorDecision.PROMOTE,
            target_id=record.target_id,
            reason=record.reason,
        )

    def _save_progress(
        self, record: ReflectionRecord, field: str, capability_id: str
    ) -> ReflectionRecord:
        data = record.model_dump(mode="python")
        data[field] = list(dict.fromkeys([*data[field], capability_id]))
        updated = ReflectionRecord.model_validate(data)
        self.store.save(updated)
        return updated

    def _finish_resolution(
        self,
        record: ReflectionRecord,
        *,
        decision: CuratorDecision,
        target_id: str | None,
        reason: str,
    ) -> ReflectionCurationOutcome:
        data = record.model_dump(mode="python")
        data.update(
            status=ReflectionStatus.RESOLVED,
            decision=decision.value,
            target_id=target_id,
            resolved_at=self.clock(),
            reason=reason,
        )
        self.store.resolve(ReflectionRecord.model_validate(data))
        return ReflectionCurationOutcome(
            candidate_id=record.id,
            decision=decision.value,
            target_id=target_id,
            resolved=True,
        )
