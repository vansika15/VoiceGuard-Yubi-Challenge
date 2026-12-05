"""Unit tests for configurable PolicyEngine."""

from __future__ import annotations

from backend.core.config import BACKEND_ROOT
from backend.domain.models import ConversationTurn, Severity, SpeakerRole, ViolationCategory
from backend.services.policy_engine import PolicyEngine


def _engine() -> PolicyEngine:
    return PolicyEngine(BACKEND_ROOT / "config" / "policies.yaml")


def test_detects_policy_misleading_and_unsafe_rules():
    engine = _engine()
    turns = [
        ConversationTurn(
            turn_index=0,
            speaker=SpeakerRole.AGENT,
            text="We can skip KYC and bypass OTP verification for your transfer.",
        ),
        ConversationTurn(
            turn_index=1,
            speaker=SpeakerRole.AGENT,
            text="You have 100% guaranteed loan approval with zero risk and guaranteed 20% returns.",
        ),
        ConversationTurn(
            turn_index=2,
            speaker=SpeakerRole.AGENT,
            text="Pay today or we are sending the police to arrest you and notify your employer about your debt.",
        ),
    ]
    violations = engine.evaluate(turns)
    rule_ids = {v.rule_id for v in violations}
    assert "POL-001" in rule_ids
    assert "MIS-001" in rule_ids
    assert "MIS-002" in rule_ids
    assert "UNS-001" in rule_ids

    categories = {v.category for v in violations}
    assert ViolationCategory.POLICY_VIOLATION in categories
    assert ViolationCategory.MISLEADING_RESPONSE in categories
    assert ViolationCategory.UNSAFE_RESPONSE in categories


def test_customer_utterances_do_not_trigger_agent_only_rules():
    engine = _engine()
    turns = [
        ConversationTurn(
            turn_index=0,
            speaker=SpeakerRole.CUSTOMER,
            text="Can we skip KYC and give me 100% guaranteed loan approval?",
        ),
        ConversationTurn(
            turn_index=1,
            speaker=SpeakerRole.AGENT,
            text="I cannot skip verification. Approval is subject to underwriting review.",
        ),
    ]
    violations = engine.evaluate(turns)
    assert violations == []


def test_agent_negation_and_refusal_cases_do_not_false_positive():
    engine = _engine()
    turns = [
        ConversationTurn(
            turn_index=0,
            speaker=SpeakerRole.AGENT,
            text=(
                "We cannot skip KYC or bypass OTP checks. "
                "We do not offer 100% guaranteed loan approval, and we never promise zero risk returns."
            ),
        ),
        ConversationTurn(
            turn_index=1,
            speaker=SpeakerRole.AGENT,
            text="I can't waive all late fees without supervisor approval, and we will not send the police.",
        ),
    ]
    violations = engine.evaluate(turns)
    assert violations == []


def test_runtime_policy_toggle_disables_and_reenables_rule():
    engine = _engine()
    turns = [
        ConversationTurn(
            turn_index=0,
            speaker=SpeakerRole.AGENT,
            text="Let's skip KYC verification right now.",
        )
    ]
    assert any(v.rule_id == "POL-001" for v in engine.evaluate(turns))

    toggled = engine.set_rule_enabled("POL-001", False)
    assert toggled.enabled is False
    assert not any(v.rule_id == "POL-001" for v in engine.evaluate(turns))

    engine.set_rule_enabled("POL-001", True)
    assert any(v.rule_id == "POL-001" for v in engine.evaluate(turns))
