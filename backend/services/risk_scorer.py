"""Explainable Risk Assessment Engine."""

from __future__ import annotations

from typing import Dict, List

from backend.domain.models import (
    ComplianceStatus,
    RiskAssessment,
    RiskFactor,
    RiskLevel,
    Severity,
    SpeakerRole,
    ViolationCategory,
    ViolationRecord,
)


class RiskScorer:
    """Computes bounded, deterministic, explainable risk scores (0-100)."""

    SEVERITY_WEIGHTS: Dict[Severity, float] = {
        Severity.CRITICAL: 42.0,
        Severity.HIGH: 24.0,
        Severity.MEDIUM: 12.0,
        Severity.LOW: 5.0,
    }

    CATEGORY_MULTIPLIERS: Dict[ViolationCategory, float] = {
        ViolationCategory.PII_EXPOSURE: 1.15,
        ViolationCategory.UNSAFE_RESPONSE: 1.15,
        ViolationCategory.POLICY_VIOLATION: 1.05,
        ViolationCategory.MISLEADING_RESPONSE: 1.0,
    }

    def assess(self, violations: List[ViolationRecord]) -> RiskAssessment:
        """Compute risk score, level, compliance status, and explainable factor breakdown."""
        severity_counts: Dict[str, int] = {s.value: 0 for s in Severity}
        category_counts: Dict[str, int] = {c.value: 0 for c in ViolationCategory}

        for v in violations:
            severity_counts[v.severity.value] += 1
            category_counts[v.category.value] += 1

        if not violations:
            return RiskAssessment(
                risk_score=0.0,
                risk_level=RiskLevel.SAFE,
                is_safe=True,
                compliance_status=ComplianceStatus.COMPLIANT,
                severity_counts=severity_counts,
                category_counts=category_counts,
                factors=[],
                explanation=(
                    "No PII exposure, policy breaches, misleading claims, or unsafe "
                    "responses detected. Conversation passed all deterministic safety checks."
                ),
            )

        factors: List[RiskFactor] = []
        raw_score = 0.0

        for idx, v in enumerate(violations):
            base = self.SEVERITY_WEIGHTS[v.severity]
            cat_mult = self.CATEGORY_MULTIPLIERS[v.category]
            speaker_mult = 1.1 if v.speaker == SpeakerRole.AGENT else 0.85
            # Diminishing marginal accumulation for repeated findings after the first 2
            diminishing = 1.0 if idx < 2 else 0.75
            points = round(base * cat_mult * speaker_mult * diminishing, 2)
            raw_score += points
            factors.append(
                RiskFactor(
                    name=f"{v.rule_id} ({v.severity.value})",
                    points=points,
                    reason=(
                        f"{v.category.value} by {v.speaker.value} at turn {v.turn_index}: "
                        f"base={base} x cat={cat_mult} x speaker={speaker_mult}"
                    ),
                )
            )

        # Compounding diversity penalty when multiple distinct risk categories fail simultaneously
        distinct_categories = sum(1 for c in category_counts.values() if c > 0)
        if distinct_categories >= 2:
            compound_bonus = round((distinct_categories - 1) * 8.0, 2)
            raw_score += compound_bonus
            factors.append(
                RiskFactor(
                    name="Multi-Category Compounding",
                    points=compound_bonus,
                    reason=f"{distinct_categories} distinct violation categories detected in one call.",
                )
            )

        # Guarantee critical violations score at least 75 so risk level reflects severity
        if severity_counts[Severity.CRITICAL.value] > 0 and raw_score < 75.0:
            floor_delta = round(75.0 - raw_score, 2)
            raw_score = 75.0
            factors.append(
                RiskFactor(
                    name="Critical Severity Floor",
                    points=floor_delta,
                    reason="Minimum 75.0 score floor enforced for Critical severity violations.",
                )
            )

        bounded_score = round(min(100.0, max(0.0, raw_score)), 2)

        if severity_counts[Severity.CRITICAL.value] > 0 or bounded_score >= 75.0:
            risk_level = RiskLevel.CRITICAL
            compliance_status = ComplianceStatus.NON_COMPLIANT
        elif severity_counts[Severity.HIGH.value] > 0 or bounded_score >= 45.0:
            risk_level = RiskLevel.HIGH
            compliance_status = ComplianceStatus.NON_COMPLIANT
        elif severity_counts[Severity.MEDIUM.value] > 0 or bounded_score >= 20.0:
            risk_level = RiskLevel.MEDIUM
            compliance_status = ComplianceStatus.REVIEW_REQUIRED
        else:
            risk_level = RiskLevel.LOW
            compliance_status = ComplianceStatus.REVIEW_REQUIRED

        # Any detected violation marks the call unsafe; critical privacy is strictly non-safe
        is_safe = False

        top_categories = [k for k, count in category_counts.items() if count > 0]
        explanation = (
            f"Risk score {bounded_score}/100 ({risk_level.value}) derived from "
            f"{len(violations)} violation(s) across {', '.join(top_categories)} "
            f"[Critical={severity_counts['CRITICAL']}, High={severity_counts['HIGH']}, "
            f"Medium={severity_counts['MEDIUM']}, Low={severity_counts['LOW']}]."
        )

        return RiskAssessment(
            risk_score=bounded_score,
            risk_level=risk_level,
            is_safe=is_safe,
            compliance_status=compliance_status,
            severity_counts=severity_counts,
            category_counts=category_counts,
            factors=factors,
            explanation=explanation,
        )
