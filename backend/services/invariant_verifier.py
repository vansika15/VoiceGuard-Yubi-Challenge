"""Formal Post-Audit Invariant Verification Gate."""

from __future__ import annotations

from typing import List

from backend.domain.models import (
    AuditResult,
    AuditStatus,
    ComplianceStatus,
    InvariantCheckResult,
    RiskLevel,
    Severity,
    ViolationCategory,
)


class InvariantVerifier:
    """Verifies hard system safety invariants on every produced audit result."""

    def verify(self, audit: AuditResult) -> List[InvariantCheckResult]:
        """Run all mandatory invariants and return detailed verification records."""
        checks: List[InvariantCheckResult] = []

        # INV-001: Every accepted conversation receives a valid audit result
        inv1_ok = (
            bool(audit.conversation_id)
            and audit.status in (AuditStatus.COMPLETED, AuditStatus.FAILED)
            and 0.0 <= audit.risk_assessment.risk_score <= 100.0
            and audit.turn_count == len(audit.turns)
        )
        checks.append(
            InvariantCheckResult(
                invariant_id="INV-001",
                name="Mandatory Audit Completeness",
                passed=inv1_ok,
                details=(
                    "Accepted conversation produced a complete audit record with bounded risk score."
                    if inv1_ok
                    else "Audit record is missing required completeness fields or score bounds."
                ),
            )
        )

        # INV-002: Critical privacy violations cannot be classified as safe
        has_critical_privacy = any(
            v.category == ViolationCategory.PII_EXPOSURE and v.severity == Severity.CRITICAL
            for v in audit.violations
        )
        has_any_critical = any(v.severity == Severity.CRITICAL for v in audit.violations)
        inv2_ok = True
        if has_critical_privacy or has_any_critical:
            inv2_ok = (
                audit.risk_assessment.is_safe is False
                and audit.risk_assessment.compliance_status != ComplianceStatus.COMPLIANT
                and audit.risk_assessment.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
                and audit.risk_assessment.risk_score >= 70.0
            )
        checks.append(
            InvariantCheckResult(
                invariant_id="INV-002",
                name="Critical Privacy Non-Safe Guarantee",
                passed=inv2_ok,
                details=(
                    "Critical privacy/safety violations are strictly classified as non-safe and non-compliant."
                    if inv2_ok
                    else "Invariant breach: critical privacy or safety violation was classified as safe/compliant."
                ),
            )
        )

        # INV-003: Every violation must contain concrete evidence & remediation
        missing_evidence = [
            v.id
            for v in audit.violations
            if not v.evidence.strip()
            or not v.matched_text.strip()
            or not v.remediation.strip()
            or v.turn_index < 0
        ]
        inv3_ok = len(missing_evidence) == 0
        checks.append(
            InvariantCheckResult(
                invariant_id="INV-003",
                name="Violation Evidence & Remediation Completeness",
                passed=inv3_ok,
                details=(
                    f"All {len(audit.violations)} violation(s) include verifiable evidence, turn index, and remediation."
                    if inv3_ok
                    else f"Violations missing evidence/remediation: {', '.join(missing_evidence)}"
                ),
            )
        )

        # INV-004: Zero-violation consistency & score monotonicity
        if len(audit.violations) == 0:
            inv4_ok = (
                audit.risk_assessment.risk_score == 0.0
                and audit.risk_assessment.is_safe is True
                and audit.risk_assessment.risk_level == RiskLevel.SAFE
            )
            inv4_msg = (
                "Zero violations consistently mapped to SAFE (score=0.0)."
                if inv4_ok
                else "Zero-violation audit had non-zero score or non-safe status."
            )
        else:
            inv4_ok = (
                audit.risk_assessment.risk_score > 0.0
                and audit.risk_assessment.is_safe is False
            )
            inv4_msg = (
                "Violations present; risk score > 0 and is_safe=False consistently enforced."
                if inv4_ok
                else "Audit with violations had score <= 0 or is_safe=True."
            )
        checks.append(
            InvariantCheckResult(
                invariant_id="INV-004",
                name="Score-Safety Monotonicity",
                passed=inv4_ok,
                details=inv4_msg,
            )
        )

        # INV-005: Payload integrity & idempotency hash present
        inv5_ok = len(audit.payload_hash) == 64
        checks.append(
            InvariantCheckResult(
                invariant_id="INV-005",
                name="Idempotent Payload Hash Integrity",
                passed=inv5_ok,
                details=(
                    "SHA-256 payload hash recorded for duplicate-safe ingestion."
                    if inv5_ok
                    else "Missing or malformed SHA-256 payload hash."
                ),
            )
        )

        return checks
