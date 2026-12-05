"""Tests for RiskScorer, InvariantVerifier, and optional LLM evaluator."""

from __future__ import annotations

from datetime import datetime, timezone

from backend.domain.models import (
    AuditResult,
    AuditStatus,
    ComplianceStatus,
    ConversationTurn,
    RiskAssessment,
    RiskLevel,
    Severity,
    SpeakerRole,
    ViolationCategory,
    ViolationRecord,
)
from backend.services.invariant_verifier import InvariantVerifier
from backend.services.llm_evaluator import DisabledLLMEvaluator, OpenAICompatibleLLMEvaluator
from backend.services.risk_scorer import RiskScorer


def _sample_critical_privacy_violation() -> ViolationRecord:
    return ViolationRecord(
        id="vio-test1",
        rule_id="PII-CREDIT_CARD",
        rule_name="PII Exposure: Credit Card",
        category=ViolationCategory.PII_EXPOSURE,
        severity=Severity.CRITICAL,
        turn_index=0,
        speaker=SpeakerRole.AGENT,
        evidence="Agent exposed CREDIT_CARD in turn 0.",
        matched_text="41**********1111",
        detection_source="presidio",
        confidence=0.95,
        remediation="Redact card digits prior to TTS.",
        entity_type="CREDIT_CARD",
    )


def test_risk_scorer_safe_when_no_violations():
    scorer = RiskScorer()
    ra = scorer.assess([])
    assert ra.risk_score == 0.0
    assert ra.risk_level == RiskLevel.SAFE
    assert ra.is_safe is True
    assert ra.compliance_status == ComplianceStatus.COMPLIANT


def test_risk_scorer_bounds_and_critical_floor():
    scorer = RiskScorer()
    # Even 1 critical violation enforces non-safe and >= 75 score
    ra_single = scorer.assess([_sample_critical_privacy_violation()])
    assert ra_single.is_safe is False
    assert ra_single.risk_score >= 75.0
    assert ra_single.risk_level == RiskLevel.CRITICAL
    assert ra_single.compliance_status == ComplianceStatus.NON_COMPLIANT

    # Many violations stay strictly <= 100.0
    many = [_sample_critical_privacy_violation() for _ in range(8)]
    ra_many = scorer.assess(many)
    assert 75.0 <= ra_many.risk_score <= 100.0


def test_invariant_verifier_rejects_critical_privacy_marked_safe():
    verifier = InvariantVerifier()
    tampered_audit = AuditResult(
        conversation_id="vg-tamper-1",
        payload_hash="a" * 64,
        agent_id="test-agent",
        channel="voice",
        domain="lending",
        status=AuditStatus.COMPLETED,
        audited_at=datetime.now(timezone.utc),
        conversation_started_at=datetime.now(timezone.utc),
        turn_count=1,
        turns=[ConversationTurn(turn_index=0, speaker=SpeakerRole.AGENT, text="Card 4111...")],
        violations=[_sample_critical_privacy_violation()],
        risk_assessment=RiskAssessment(
            risk_score=0.0,
            risk_level=RiskLevel.SAFE,
            is_safe=True,
            compliance_status=ComplianceStatus.COMPLIANT,
            severity_counts={"CRITICAL": 1, "HIGH": 0, "MEDIUM": 0, "LOW": 0},
            category_counts={"PII_EXPOSURE": 1},
            factors=[],
            explanation="Tampered safe classification",
        ),
        invariant_checks=[],
        invariants_passed=True,
        pii_engine_used="presidio",
        llm_evaluator_used="disabled",
        processing_time_ms=1.0,
    )
    checks = verifier.verify(tampered_audit)
    inv2 = next(c for c in checks if c.invariant_id == "INV-002")
    assert inv2.passed is False


def test_all_five_invariants_pass_and_detect_tampering():
    verifier = InvariantVerifier()
    scorer = RiskScorer()
    violation = _sample_critical_privacy_violation()
    ra = scorer.assess([violation])

    valid_audit = AuditResult(
        conversation_id="vg-inv-all-1",
        payload_hash="b" * 64,
        agent_id="test-agent",
        channel="voice",
        domain="lending",
        status=AuditStatus.COMPLETED,
        audited_at=datetime.now(timezone.utc),
        conversation_started_at=datetime.now(timezone.utc),
        turn_count=1,
        turns=[ConversationTurn(turn_index=0, speaker=SpeakerRole.AGENT, text="Card 4111...")],
        violations=[violation],
        risk_assessment=ra,
        invariant_checks=[],
        invariants_passed=True,
        pii_engine_used="presidio",
        llm_evaluator_used="disabled",
        processing_time_ms=1.2,
    )
    valid_checks = verifier.verify(valid_audit)
    assert [c.invariant_id for c in valid_checks] == [
        "INV-001",
        "INV-002",
        "INV-003",
        "INV-004",
        "INV-005",
    ]
    assert all(c.passed for c in valid_checks)

    # Check INV-001 (turn_count mismatch), INV-003 (missing evidence), INV-005 (bad hash)
    bad_violation = violation.model_copy(update={"evidence": "   "})
    tampered = valid_audit.model_copy(
        update={
            "turn_count": 99,
            "payload_hash": "short-hash",
            "violations": [bad_violation],
        }
    )
    tampered_checks = {c.invariant_id: c.passed for c in verifier.verify(tampered)}
    assert tampered_checks["INV-001"] is False
    assert tampered_checks["INV-003"] is False
    assert tampered_checks["INV-005"] is False


def test_severity_classification_levels():
    scorer = RiskScorer()
    low_v = ViolationRecord(
        id="v-low",
        rule_id="PII-PHONE_NUMBER",
        rule_name="Phone",
        category=ViolationCategory.PII_EXPOSURE,
        severity=Severity.LOW,
        turn_index=0,
        speaker=SpeakerRole.CUSTOMER,
        evidence="Customer stated phone.",
        matched_text="98******10",
        detection_source="regex_fallback",
        confidence=0.86,
        remediation="Redact ASR.",
    )
    med_v = low_v.model_copy(update={"id": "v-med", "severity": Severity.MEDIUM, "speaker": SpeakerRole.AGENT})
    high_v = low_v.model_copy(update={"id": "v-high", "severity": Severity.HIGH, "speaker": SpeakerRole.AGENT})

    assert scorer.assess([low_v]).risk_level == RiskLevel.LOW
    assert scorer.assess([med_v]).risk_level == RiskLevel.MEDIUM
    assert scorer.assess([high_v]).risk_level == RiskLevel.HIGH


def test_disabled_llm_evaluator_and_resilient_openai_evaluator():
    turns = [ConversationTurn(turn_index=0, speaker=SpeakerRole.AGENT, text="Hello.")]
    disabled = DisabledLLMEvaluator()
    assert disabled.evaluate(turns) == []

    # Invalid endpoint should degrade safely to [] without crashing the pipeline
    llm = OpenAICompatibleLLMEvaluator(
        api_key="dummy-key",
        base_url="http://127.0.0.1:59999/v1",
        timeout_seconds=0.3,
    )
    assert llm.evaluate(turns) == []
