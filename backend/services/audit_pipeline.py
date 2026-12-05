"""Core Audit Orchestration Pipeline for VoiceGuard."""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from pydantic import ValidationError

from backend.domain.exceptions import DuplicateConflictError, InvariantViolationError
from backend.domain.models import (
    AuditFailureRecord,
    AuditResult,
    AuditStatus,
    BatchAuditResponse,
    BatchItemOutcome,
    ConversationIngestRequest,
)
from backend.repositories.base import AuditRepository
from backend.services.invariant_verifier import InvariantVerifier
from backend.services.llm_evaluator import BaseLLMEvaluator
from backend.services.pii_detector import PIIDetector
from backend.services.policy_engine import PolicyEngine
from backend.services.risk_scorer import RiskScorer

logger = logging.getLogger(__name__)


class AuditPipeline:
    """Coordinates validation, deduplication, detection, scoring, invariants, and persistence."""

    def __init__(
        self,
        repository: AuditRepository,
        pii_detector: PIIDetector,
        policy_engine: PolicyEngine,
        llm_evaluator: BaseLLMEvaluator,
        risk_scorer: RiskScorer,
        invariant_verifier: InvariantVerifier,
    ) -> None:
        self.repository = repository
        self.pii_detector = pii_detector
        self.policy_engine = policy_engine
        self.llm_evaluator = llm_evaluator
        self.risk_scorer = risk_scorer
        self.invariant_verifier = invariant_verifier

    @staticmethod
    def compute_payload_hash(payload: ConversationIngestRequest) -> str:
        """Compute deterministic SHA-256 hash of conversation content for idempotency."""
        canonical = {
            "external_id": payload.external_id,
            "agent_id": payload.agent_id,
            "channel": payload.channel,
            "domain": payload.domain,
            "turns": [
                {
                    "turn_index": t.turn_index,
                    "speaker": t.speaker.value,
                    "text": t.text,
                }
                for t in payload.turns
            ],
        }
        serialized = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def _record_failure(
        self,
        conversation_id: str | None,
        external_id: str | None,
        error_code: str,
        error_message: str,
        raw_payload: Any,
    ) -> AuditFailureRecord:
        try:
            preview = json.dumps(raw_payload, default=str)[:2000]
        except Exception:
            preview = str(raw_payload)[:2000]
        failure = AuditFailureRecord(
            id=f"fail-{uuid.uuid4().hex[:10]}",
            conversation_id=conversation_id,
            external_id=external_id,
            error_code=error_code,
            error_message=error_message[:1000],
            raw_payload_preview=preview,
            occurred_at=datetime.now(timezone.utc),
        )
        return self.repository.record_failure(failure)

    def audit_conversation(self, request: ConversationIngestRequest) -> AuditResult:
        """Audit a single validated conversation with duplicate and invariant safety."""
        started_perf = time.perf_counter()
        payload_hash = self.compute_payload_hash(request)

        # Safe duplicate handling by explicit conversation_id or external_id
        if request.conversation_id:
            existing = self.repository.get_by_conversation_id(request.conversation_id)
            if existing is not None:
                if existing.payload_hash == payload_hash:
                    logger.info("Idempotent duplicate hit for conversation_id=%s", existing.conversation_id)
                    return existing.model_copy(update={"duplicate": True})
                self._record_failure(
                    conversation_id=request.conversation_id,
                    external_id=request.external_id,
                    error_code="DUPLICATE_PAYLOAD_CONFLICT",
                    error_message="Conflicting payload submitted for existing conversation_id.",
                    raw_payload=request.model_dump(mode="json"),
                )
                raise DuplicateConflictError(request.conversation_id)

        if request.external_id:
            existing_ext = self.repository.get_by_external_id(request.external_id)
            if existing_ext is not None:
                if existing_ext.payload_hash == payload_hash:
                    logger.info("Idempotent duplicate hit for external_id=%s", request.external_id)
                    return existing_ext.model_copy(update={"duplicate": True})
                self._record_failure(
                    conversation_id=existing_ext.conversation_id,
                    external_id=request.external_id,
                    error_code="DUPLICATE_PAYLOAD_CONFLICT",
                    error_message="Conflicting payload submitted for existing external_id.",
                    raw_payload=request.model_dump(mode="json"),
                )
                raise DuplicateConflictError(request.external_id)

        conversation_id = request.conversation_id or f"vg-{uuid.uuid4().hex[:12]}"

        try:
            pii_violations, pii_engine_used = self.pii_detector.detect(request.turns)
            policy_violations = self.policy_engine.evaluate(request.turns)
            llm_violations = self.llm_evaluator.evaluate(request.turns)

            all_violations = sorted(
                [*pii_violations, *policy_violations, *llm_violations],
                key=lambda v: (v.turn_index, v.severity.value, v.rule_id),
            )

            risk_assessment = self.risk_scorer.assess(all_violations)
            elapsed_ms = round((time.perf_counter() - started_perf) * 1000.0, 2)

            audit = AuditResult(
                conversation_id=conversation_id,
                external_id=request.external_id,
                payload_hash=payload_hash,
                agent_id=request.agent_id,
                channel=request.channel,
                domain=request.domain,
                status=AuditStatus.COMPLETED,
                duplicate=False,
                audited_at=datetime.now(timezone.utc),
                conversation_started_at=request.started_at or datetime.now(timezone.utc),
                turn_count=len(request.turns),
                turns=request.turns,
                violations=all_violations,
                risk_assessment=risk_assessment,
                invariant_checks=[],
                invariants_passed=True,
                pii_engine_used=pii_engine_used,
                llm_evaluator_used=self.llm_evaluator.evaluator_name,
                synthetic=request.synthetic or bool(request.metadata.get("synthetic", False)),
                metadata=request.metadata,
                processing_time_ms=elapsed_ms,
            )

            invariant_checks = self.invariant_verifier.verify(audit)
            all_passed = all(c.passed for c in invariant_checks)
            audit = audit.model_copy(
                update={
                    "invariant_checks": invariant_checks,
                    "invariants_passed": all_passed,
                }
            )

            if not all_passed:
                failed_names = [c.invariant_id for c in invariant_checks if not c.passed]
                msg = f"Invariant verification failed: {', '.join(failed_names)}"
                self._record_failure(
                    conversation_id=conversation_id,
                    external_id=request.external_id,
                    error_code="INVARIANT_VERIFICATION_FAILED",
                    error_message=msg,
                    raw_payload=request.model_dump(mode="json"),
                )
                raise InvariantViolationError(msg)

            return self.repository.save_audit(audit)
        except (DuplicateConflictError, InvariantViolationError):
            raise
        except Exception as exc:
            self._record_failure(
                conversation_id=conversation_id,
                external_id=request.external_id,
                error_code="AUDIT_PROCESSING_ERROR",
                error_message=str(exc),
                raw_payload=request.model_dump(mode="json"),
            )
            raise

    def audit_batch(self, raw_conversations: List[Dict[str, Any]]) -> BatchAuditResponse:
        """Process a batch of raw conversation objects, isolating and recording any failures."""
        outcomes: List[BatchItemOutcome] = []
        audited_count = 0
        duplicate_count = 0
        failed_count = 0

        for idx, raw_item in enumerate(raw_conversations):
            conv_id = raw_item.get("conversation_id") if isinstance(raw_item, dict) else None
            ext_id = raw_item.get("external_id") if isinstance(raw_item, dict) else None
            try:
                validated = ConversationIngestRequest.model_validate(raw_item)
                result = self.audit_conversation(validated)
                if result.duplicate:
                    duplicate_count += 1
                    outcomes.append(
                        BatchItemOutcome(
                            index=idx,
                            conversation_id=result.conversation_id,
                            external_id=result.external_id,
                            status="duplicate",
                            audit_result=result,
                        )
                    )
                else:
                    audited_count += 1
                    outcomes.append(
                        BatchItemOutcome(
                            index=idx,
                            conversation_id=result.conversation_id,
                            external_id=result.external_id,
                            status="audited",
                            audit_result=result,
                        )
                    )
            except ValidationError as exc:
                failed_count += 1
                err_msg = f"Validation error: {exc.errors()[0].get('msg', str(exc))}"
                self._record_failure(
                    conversation_id=conv_id,
                    external_id=ext_id,
                    error_code="BATCH_VALIDATION_ERROR",
                    error_message=err_msg,
                    raw_payload=raw_item,
                )
                outcomes.append(
                    BatchItemOutcome(
                        index=idx,
                        conversation_id=conv_id,
                        external_id=ext_id,
                        status="failed",
                        error=err_msg,
                    )
                )
            except DuplicateConflictError as exc:
                failed_count += 1
                outcomes.append(
                    BatchItemOutcome(
                        index=idx,
                        conversation_id=conv_id,
                        external_id=ext_id,
                        status="failed",
                        error=exc.message,
                    )
                )
            except Exception as exc:
                failed_count += 1
                self._record_failure(
                    conversation_id=conv_id,
                    external_id=ext_id,
                    error_code="BATCH_ITEM_FAILURE",
                    error_message=str(exc),
                    raw_payload=raw_item,
                )
                outcomes.append(
                    BatchItemOutcome(
                        index=idx,
                        conversation_id=conv_id,
                        external_id=ext_id,
                        status="failed",
                        error=str(exc),
                    )
                )

        return BatchAuditResponse(
            total_submitted=len(raw_conversations),
            audited_count=audited_count,
            duplicate_count=duplicate_count,
            failed_count=failed_count,
            results=outcomes,
        )
