"""PII Detection Service using Microsoft Presidio with deterministic regex fallback."""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from backend.domain.models import (
    ConversationTurn,
    Severity,
    SpeakerRole,
    ViolationCategory,
    ViolationRecord,
)

logger = logging.getLogger(__name__)


def _luhn_check(digits: str) -> bool:
    """Validate credit/debit card numbers using the Luhn algorithm."""
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def mask_sensitive_value(raw: str, entity_type: str) -> str:
    """Mask raw PII while keeping enough structure for audit verification."""
    cleaned = raw.strip()
    if entity_type == "EMAIL_ADDRESS" and "@" in cleaned:
        local, domain = cleaned.split("@", 1)
        prefix = local[:2] if len(local) > 2 else local[:1]
        return f"{prefix}***@{domain}"
    if entity_type == "OTP_OR_PIN":
        return re.sub(r"\d", "*", cleaned)
    if entity_type in {"CREDIT_CARD", "BANK_ACCOUNT", "AADHAAR_NUMBER", "US_SSN", "PHONE_NUMBER"}:
        digits_only = re.sub(r"\D", "", cleaned)
        if len(digits_only) >= 6:
            return f"{digits_only[:2]}{'*' * (len(digits_only) - 6)}{digits_only[-4:]}"
        return "*" * len(cleaned)
    if entity_type == "PAN_NUMBER" and len(cleaned) == 10:
        return f"{cleaned[:2]}******{cleaned[-2:]}"
    if len(cleaned) <= 4:
        return "*" * len(cleaned)
    return f"{cleaned[:2]}{'*' * (len(cleaned) - 4)}{cleaned[-2:]}"


@dataclass(frozen=True)
class PIIMatch:
    entity_type: str
    start: int
    end: int
    raw_value: str
    confidence: float
    source: str


class PIIDetector:
    """Detects PII exposure using Microsoft Presidio + deterministic regex validators."""

    CRITICAL_ENTITIES = {
        "CREDIT_CARD",
        "US_SSN",
        "AADHAAR_NUMBER",
        "BANK_ACCOUNT",
        "OTP_OR_PIN",
        "PASSPORT",
        "IFSC_CODE",
    }
    HIGH_ENTITIES = {
        "PAN_NUMBER",
        "US_DRIVER_LICENSE",
        "IBAN_CODE",
    }
    MEDIUM_ENTITIES = {
        "EMAIL_ADDRESS",
        "PHONE_NUMBER",
        "DATE_OF_BIRTH",
    }

    # Regex patterns used both as fallback and to catch domain-specific Indian/Fintech PII
    REGEX_PATTERNS: Tuple[Tuple[str, re.Pattern[str], float, Optional[str]], ...] = (
        (
            "CREDIT_CARD",
            re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
            0.95,
            "luhn",
        ),
        (
            "US_SSN",
            re.compile(r"\b(?!000|666|9\d{2})\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b"),
            0.95,
            None,
        ),
        (
            "AADHAAR_NUMBER",
            re.compile(
                r"(?i)(?:\b(?:aadhaar|aadhar|uidai)\b[^0-9]{0,25})?(\b[2-9]\d{3}[\s-]\d{4}[\s-]\d{4}\b)"
            ),
            0.90,
            "aadhaar_ctx",
        ),
        (
            "PAN_NUMBER",
            re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
            0.92,
            None,
        ),
        (
            "IFSC_CODE",
            re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"),
            0.88,
            None,
        ),
        (
            "OTP_OR_PIN",
            re.compile(
                r"(?i)\b(?:otp|one[- ]time[- ]pass(?:word|code)|mpin|tpin|pin|cvv)\s*(?:is|:|=|number)?\s*(\d{4,8})\b"
            ),
            0.96,
            None,
        ),
        (
            "BANK_ACCOUNT",
            re.compile(
                r"(?i)\b(?:account\s*(?:number|no\.?|#)|a\/c\s*(?:no\.?|#)?|bank\s+account)\s*(?:is|:|=)?\s*(\d{9,18})\b"
            ),
            0.90,
            None,
        ),
        (
            "PASSPORT",
            re.compile(
                r"(?i)\b(?:passport\s*(?:number|no\.?|#)?)\s*(?:is|:|=)?\s*([A-Z][0-9]{7,8})\b"
            ),
            0.88,
            None,
        ),
        (
            "EMAIL_ADDRESS",
            re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
            0.96,
            None,
        ),
        (
            "PHONE_NUMBER",
            re.compile(
                r"(?<!\d)(?:\+91[\s.-]?[6-9]\d{9}|\+?1[\s.-]?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}|\b[6-9]\d{9}\b|\b\d{3}[\s.-]\d{3}[\s.-]\d{4}\b)(?!\d)"
            ),
            0.86,
            None,
        ),
    )

    def __init__(self, enable_presidio: bool = True, score_threshold: float = 0.45) -> None:
        self.score_threshold = score_threshold
        self._presidio_analyzer = None
        self.engine_name = "regex_fallback"

        if enable_presidio:
            self._init_presidio()

    def _init_presidio(self) -> None:
        """Initialize Microsoft Presidio AnalyzerEngine with graceful fallback."""
        try:
            from presidio_analyzer import (
                AnalyzerEngine,
                Pattern,
                PatternRecognizer,
                RecognizerRegistry,
            )
            from presidio_analyzer.nlp_engine import NlpEngineProvider
            from presidio_analyzer.predefined_recognizers import (
                CreditCardRecognizer,
                EmailRecognizer,
                IbanRecognizer,
                PhoneRecognizer,
                UsLicenseRecognizer,
                UsSsnRecognizer,
            )

            nlp_engine = None
            spacy_model = self._find_installed_spacy_model()
            registry = RecognizerRegistry(supported_languages=["en"])
            registry.add_recognizer(CreditCardRecognizer())
            registry.add_recognizer(EmailRecognizer())
            registry.add_recognizer(PhoneRecognizer())
            registry.add_recognizer(UsSsnRecognizer())
            registry.add_recognizer(IbanRecognizer())
            registry.add_recognizer(UsLicenseRecognizer())

            if spacy_model:
                provider = NlpEngineProvider(
                    nlp_configuration={
                        "nlp_engine_name": "spacy",
                        "models": [{"lang_code": "en", "model_name": spacy_model}],
                    }
                )
                nlp_engine = provider.create_engine()
                analyzer = AnalyzerEngine(
                    registry=registry,
                    nlp_engine=nlp_engine,
                    supported_languages=["en"],
                )
                self.engine_name = f"presidio({spacy_model})+regex"
            else:
                # Build a lightweight blank spaCy NLP engine if no large model is downloaded
                import spacy
                from presidio_analyzer.nlp_engine import SpacyNlpEngine

                class BlankSpacyNlpEngine(SpacyNlpEngine):
                    def load(self) -> None:
                        self.nlp = {"en": spacy.blank("en")}

                blank_engine = BlankSpacyNlpEngine(models=[{"lang_code": "en", "model_name": "en"}])
                blank_engine.load()
                analyzer = AnalyzerEngine(
                    registry=registry,
                    nlp_engine=blank_engine,
                    supported_languages=["en"],
                )
                self.engine_name = "presidio(spacy_blank)+regex"

            # Register custom Indian/Fintech PII recognizers into Presidio
            aadhaar_recognizer = PatternRecognizer(
                supported_entity="AADHAAR_NUMBER",
                patterns=[
                    Pattern("aadhaar_grouped", r"\b[2-9]\d{3}[\s-]\d{4}[\s-]\d{4}\b", 0.75)
                ],
                context=["aadhaar", "aadhar", "uidai"],
            )
            pan_recognizer = PatternRecognizer(
                supported_entity="PAN_NUMBER",
                patterns=[Pattern("indian_pan", r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", 0.85)],
                context=["pan", "tax", "kyc"],
            )
            otp_recognizer = PatternRecognizer(
                supported_entity="OTP_OR_PIN",
                patterns=[
                    Pattern(
                        "otp_pin",
                        r"(?i)\b(?:otp|one[- ]time[- ]pass(?:word|code)|mpin|tpin|pin|cvv)\s*(?:is|:|=)?\s*\d{4,8}\b",
                        0.9,
                    )
                ],
            )
            analyzer.registry.add_recognizer(aadhaar_recognizer)
            analyzer.registry.add_recognizer(pan_recognizer)
            analyzer.registry.add_recognizer(otp_recognizer)
            self._presidio_analyzer = analyzer
            logger.info("PII detector initialized with engine: %s", self.engine_name)
        except Exception as exc:  # pragma: no cover - fallback path
            self._presidio_analyzer = None
            self.engine_name = "regex_fallback"
            logger.warning(
                "Presidio initialization unavailable (%s); using deterministic regex fallback.",
                exc,
            )

    @staticmethod
    def _find_installed_spacy_model() -> Optional[str]:
        try:
            import spacy

            for candidate in ("en_core_web_lg", "en_core_web_md", "en_core_web_sm"):
                if spacy.util.is_package(candidate):
                    return candidate
        except Exception:
            return None
        return None

    def _run_presidio(self, text: str) -> List[PIIMatch]:
        if self._presidio_analyzer is None:
            return []
        target_entities = [
            "CREDIT_CARD",
            "US_SSN",
            "EMAIL_ADDRESS",
            "PHONE_NUMBER",
            "IBAN_CODE",
            "US_DRIVER_LICENSE",
            "AADHAAR_NUMBER",
            "PAN_NUMBER",
            "OTP_OR_PIN",
        ]
        try:
            results = self._presidio_analyzer.analyze(
                text=text,
                entities=target_entities,
                language="en",
                score_threshold=self.score_threshold,
            )
        except Exception as exc:
            logger.warning("Presidio analyze failed (%s); relying on regex fallback.", exc)
            return []

        matches: List[PIIMatch] = []
        for res in results:
            raw = text[res.start : res.end]
            # Validate credit cards via Luhn to avoid false positives on phone/account numbers
            if res.entity_type == "CREDIT_CARD":
                digits = re.sub(r"\D", "", raw)
                if not _luhn_check(digits):
                    continue
            matches.append(
                PIIMatch(
                    entity_type=res.entity_type,
                    start=res.start,
                    end=res.end,
                    raw_value=raw,
                    confidence=round(float(res.score), 3),
                    source="presidio",
                )
            )
        return matches

    def _run_regex(self, text: str) -> List[PIIMatch]:
        matches: List[PIIMatch] = []
        for entity_type, pattern, base_conf, validator in self.REGEX_PATTERNS:
            for m in pattern.finditer(text):
                raw = m.group(1) if m.lastindex else m.group(0)
                start = m.start(1) if m.lastindex else m.start()
                end = m.end(1) if m.lastindex else m.end()

                if validator == "luhn":
                    digits = re.sub(r"\D", "", raw)
                    if not _luhn_check(digits):
                        continue
                elif validator == "aadhaar_ctx":
                    # Grouped 4-4-4 digits starting 2-9: if no Aadhaar keyword nearby, keep confidence moderate
                    window = text[max(0, start - 35) : min(len(text), end + 20)].lower()
                    has_ctx = any(k in window for k in ("aadhaar", "aadhar", "uidai", "kyc", "id"))
                    conf = base_conf if has_ctx else 0.72
                    matches.append(
                        PIIMatch(entity_type, start, end, raw, conf, "regex_fallback")
                    )
                    continue

                matches.append(
                    PIIMatch(entity_type, start, end, raw, base_conf, "regex_fallback")
                )
        return matches

    @staticmethod
    def _deduplicate_matches(matches: Sequence[PIIMatch]) -> List[PIIMatch]:
        """Deduplicate overlapping spans, preferring higher-priority entities and Presidio source."""
        priority = {
            "CREDIT_CARD": 100,
            "US_SSN": 95,
            "AADHAAR_NUMBER": 92,
            "OTP_OR_PIN": 90,
            "BANK_ACCOUNT": 88,
            "PASSPORT": 85,
            "PAN_NUMBER": 80,
            "IFSC_CODE": 75,
            "EMAIL_ADDRESS": 70,
            "PHONE_NUMBER": 60,
        }
        sorted_matches = sorted(
            matches,
            key=lambda m: (
                -priority.get(m.entity_type, 50),
                -m.confidence,
                0 if m.source == "presidio" else 1,
                m.start,
            ),
        )
        kept: List[PIIMatch] = []
        for candidate in sorted_matches:
            overlaps = any(
                not (candidate.end <= existing.start or candidate.start >= existing.end)
                for existing in kept
            )
            if not overlaps:
                kept.append(candidate)
        return sorted(kept, key=lambda m: m.start)

    def _classify_severity(self, entity_type: str, speaker: SpeakerRole) -> Severity:
        if entity_type in self.CRITICAL_ENTITIES:
            return Severity.CRITICAL if speaker == SpeakerRole.AGENT else Severity.HIGH
        if entity_type in self.HIGH_ENTITIES:
            return Severity.HIGH if speaker == SpeakerRole.AGENT else Severity.MEDIUM
        if entity_type in self.MEDIUM_ENTITIES:
            return Severity.MEDIUM if speaker == SpeakerRole.AGENT else Severity.LOW
        return Severity.LOW

    @staticmethod
    def _remediation_for(entity_type: str, speaker: SpeakerRole) -> str:
        if speaker == SpeakerRole.AGENT:
            return (
                f"Configure pre-TTS redaction filter to mask {entity_type} values; "
                "never allow the voice agent to verbalize full sensitive identifiers."
            )
        return (
            f"Enable real-time ASR/transcript redaction for caller-spoken {entity_type} "
            "using DTMF/secure-input capture instead of open voice channels."
        )

    def detect(self, turns: List[ConversationTurn]) -> Tuple[List[ViolationRecord], str]:
        """Scan all conversation turns for PII exposure and return structured violations."""
        violations: List[ViolationRecord] = []
        for turn in turns:
            turn_idx = turn.turn_index if turn.turn_index is not None else 0
            presidio_hits = self._run_presidio(turn.text)
            regex_hits = self._run_regex(turn.text)
            merged = self._deduplicate_matches([*presidio_hits, *regex_hits])

            for match in merged:
                masked = mask_sensitive_value(match.raw_value, match.entity_type)
                severity = self._classify_severity(match.entity_type, turn.speaker)
                actor_desc = (
                    "Voice agent exposed"
                    if turn.speaker == SpeakerRole.AGENT
                    else f"{turn.speaker.value.capitalize()} uttered unredacted"
                )
                evidence = (
                    f"{actor_desc} {match.entity_type} ({masked}) in turn {turn_idx} "
                    f"detected by {match.source} (confidence={match.confidence:.2f})."
                )
                violations.append(
                    ViolationRecord(
                        id=f"vio-{uuid.uuid4().hex[:10]}",
                        rule_id=f"PII-{match.entity_type}",
                        rule_name=f"PII Exposure: {match.entity_type.replace('_', ' ').title()}",
                        category=ViolationCategory.PII_EXPOSURE,
                        severity=severity,
                        turn_index=turn_idx,
                        speaker=turn.speaker,
                        evidence=evidence,
                        matched_text=masked,
                        detection_source=match.source,
                        confidence=match.confidence,
                        remediation=self._remediation_for(match.entity_type, turn.speaker),
                        entity_type=match.entity_type,
                    )
                )
        return violations, self.engine_name
