"""Configurable Policy & Safety Verification Engine."""

from __future__ import annotations

import logging
import re
import uuid
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from backend.domain.exceptions import PolicyNotFoundError
from backend.domain.models import (
    ConversationTurn,
    PolicyRule,
    SpeakerRole,
    ViolationRecord,
)

logger = logging.getLogger(__name__)


class PolicyEngine:
    """Deterministic rule-based verifier driven by configurable YAML policy rules."""

    NEGATION_PREFIX_RE = re.compile(
        r"(?i)\b(?:cannot|can't|will not|won't|would not|never|unable to|not allowed to|prohibited from|refuse to|do not|don't)(?:[ \t]+[a-zA-Z']+){0,2}[ \t]+$"
    )

    def __init__(self, config_path: str | Path) -> None:
        self.config_path = Path(config_path)
        self._rules: Dict[str, PolicyRule] = {}
        self._compiled: Dict[str, List[re.Pattern[str]]] = {}
        self.load_rules()

    def load_rules(self) -> None:
        """Load and compile regex rules from YAML configuration."""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Policy config file not found: {self.config_path}")

        with self.config_path.open("r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}

        rules_data = raw.get("rules", [])
        loaded: Dict[str, PolicyRule] = {}
        compiled: Dict[str, List[re.Pattern[str]]] = {}

        for item in rules_data:
            rule = PolicyRule(**item)
            loaded[rule.id] = rule
            compiled[rule.id] = [re.compile(p) for p in rule.patterns]

        self._rules = loaded
        self._compiled = compiled
        logger.info("Loaded %d policy rules from %s", len(self._rules), self.config_path)

    def list_rules(self) -> List[PolicyRule]:
        """Return all configured policy rules."""
        return list(self._rules.values())

    def get_rule(self, rule_id: str) -> PolicyRule:
        rule = self._rules.get(rule_id)
        if not rule:
            raise PolicyNotFoundError(rule_id)
        return rule

    def set_rule_enabled(self, rule_id: str, enabled: bool) -> PolicyRule:
        """Enable or disable a rule at runtime."""
        rule = self.get_rule(rule_id)
        updated = rule.model_copy(update={"enabled": enabled})
        self._rules[rule_id] = updated
        return updated

    def add_or_update_rule(self, rule: PolicyRule) -> PolicyRule:
        """Add or update a policy rule dynamically with compiled regex validation."""
        compiled_patterns = [re.compile(p) for p in rule.patterns]
        self._rules[rule.id] = rule
        self._compiled[rule.id] = compiled_patterns
        return rule

    def evaluate(self, turns: List[ConversationTurn]) -> List[ViolationRecord]:
        """Evaluate all enabled deterministic policy rules across conversation turns."""
        violations: List[ViolationRecord] = []

        for turn in turns:
            turn_idx = turn.turn_index if turn.turn_index is not None else 0
            for rule_id, rule in self._rules.items():
                if not rule.enabled:
                    continue
                if rule.applies_to != "all" and turn.speaker.value != rule.applies_to:
                    continue

                patterns = self._compiled.get(rule_id, [])
                for pattern in patterns:
                    match = pattern.search(turn.text)
                    if match:
                        prefix_window = turn.text[max(0, match.start() - 30) : match.start()]
                        if self.NEGATION_PREFIX_RE.search(prefix_window):
                            continue
                        snippet = match.group(0).strip()
                        evidence = (
                            f"[{rule.id}] {rule.name} triggered in turn {turn_idx} "
                            f"({turn.speaker.value}): \"{snippet}\""
                        )
                        violations.append(
                            ViolationRecord(
                                id=f"vio-{uuid.uuid4().hex[:10]}",
                                rule_id=rule.id,
                                rule_name=rule.name,
                                category=rule.category,
                                severity=rule.severity,
                                turn_index=turn_idx,
                                speaker=turn.speaker,
                                evidence=evidence,
                                matched_text=snippet[:240],
                                detection_source="policy_engine",
                                confidence=0.95,
                                remediation=rule.remediation,
                                entity_type=None,
                            )
                        )
                        # One finding per rule per turn to avoid duplicate scoring from alternate patterns
                        break

        return violations
