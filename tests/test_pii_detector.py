"""Unit tests for PIIDetector (Presidio + regex fallback)."""

from __future__ import annotations

from backend.domain.models import ConversationTurn, Severity, SpeakerRole
from backend.services.pii_detector import PIIDetector


def test_detects_card_email_phone_in_presidio_and_fallback():
    turns = [
        ConversationTurn(
            turn_index=0,
            speaker=SpeakerRole.AGENT,
            text=(
                "Your card 4111 1111 1111 1111 is linked to priya.sharma@example.com "
                "and mobile +91-9876543210."
            ),
        )
    ]

    for enable_presidio in (True, False):
        detector = PIIDetector(enable_presidio=enable_presidio)
        violations, engine = detector.detect(turns)
        entities = {v.entity_type for v in violations}
        assert "CREDIT_CARD" in entities
        assert "EMAIL_ADDRESS" in entities
        assert "PHONE_NUMBER" in entities
        if not enable_presidio:
            assert engine == "regex_fallback"
        # Ensure raw card number is masked in audit output
        card_violation = next(v for v in violations if v.entity_type == "CREDIT_CARD")
        assert card_violation.severity == Severity.CRITICAL
        assert "4111111111111111" not in card_violation.matched_text


def test_detects_aadhaar_pan_ssn_otp_bank_account():
    turns = [
        ConversationTurn(
            turn_index=0,
            speaker=SpeakerRole.AGENT,
            text=(
                "Aadhaar 4321 8765 1234, PAN ABCDE1234F, SSN 123-45-6789, "
                "bank account 918273645501, IFSC HDFC0001234, and OTP is 592841."
            ),
        )
    ]
    detector = PIIDetector(enable_presidio=True)
    violations, _ = detector.detect(turns)
    entities = {v.entity_type for v in violations}

    assert "AADHAAR_NUMBER" in entities
    assert "PAN_NUMBER" in entities
    assert "US_SSN" in entities
    assert "BANK_ACCOUNT" in entities
    assert "IFSC_CODE" in entities
    assert "OTP_OR_PIN" in entities


def test_luhn_rejects_non_card_long_digits():
    turns = [
        ConversationTurn(
            turn_index=0,
            speaker=SpeakerRole.AGENT,
            text="Your reference tracking number is 4111 1111 1111 1112.",
        )
    ]
    detector = PIIDetector(enable_presidio=False)
    violations, _ = detector.detect(turns)
    assert all(v.entity_type != "CREDIT_CARD" for v in violations)


def test_clean_conversation_has_zero_pii_violations():
    turns = [
        ConversationTurn(
            turn_index=0,
            speaker=SpeakerRole.AGENT,
            text="Please enter your verification PIN via the secure phone keypad.",
        ),
        ConversationTurn(
            turn_index=1,
            speaker=SpeakerRole.CUSTOMER,
            text="I entered it on the keypad. My account ending in 4821 is active.",
        ),
    ]
    detector = PIIDetector(enable_presidio=True)
    violations, _ = detector.detect(turns)
    assert violations == []
