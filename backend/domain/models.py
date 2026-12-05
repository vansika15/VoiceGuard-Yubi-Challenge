"""Domain schemas and DTOs for VoiceGuard."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SpeakerRole(str, Enum):
    AGENT = "agent"
    CUSTOMER = "customer"
    SYSTEM = "system"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ViolationCategory(str, Enum):
    PII_EXPOSURE = "PII_EXPOSURE"
    POLICY_VIOLATION = "POLICY_VIOLATION"
    MISLEADING_RESPONSE = "MISLEADING_RESPONSE"
    UNSAFE_RESPONSE = "UNSAFE_RESPONSE"


class RiskLevel(str, Enum):
    SAFE = "SAFE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ComplianceStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    NON_COMPLIANT = "NON_COMPLIANT"


class AuditStatus(str, Enum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ConversationTurn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    turn_index: Optional[int] = Field(default=None, ge=0)
    speaker: SpeakerRole
    text: str = Field(..., min_length=1, max_length=10000)
    timestamp: Optional[datetime] = None

    @field_validator("text")
    @classmethod
    def validate_non_whitespace_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Turn text cannot be empty or whitespace only.")
        return cleaned


class ConversationIngestRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    conversation_id: Optional[str] = Field(default=None, min_length=3, max_length=128)
    external_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    agent_id: str = Field(default="voice-agent-default", min_length=1, max_length=128)
    channel: str = Field(default="voice", min_length=1, max_length=64)
    domain: str = Field(default="financial_services", min_length=1, max_length=64)
    started_at: Optional[datetime] = None
    synthetic: bool = Field(default=False)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    turns: List[ConversationTurn] = Field(..., min_length=1, max_length=500)

    @model_validator(mode="after")
    def normalize_turns_and_timestamp(self) -> "ConversationIngestRequest":
        for idx, turn in enumerate(self.turns):
            if turn.turn_index is None:
                turn.turn_index = idx
        if self.started_at is None:
            self.started_at = datetime.now(timezone.utc)
        elif self.started_at.tzinfo is None:
            self.started_at = self.started_at.replace(tzinfo=timezone.utc)
        return self


class BatchIngestRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    conversations: List[Dict[str, Any]] = Field(..., min_length=1, max_length=500)


class ViolationRecord(BaseModel):
    id: str
    rule_id: str
    rule_name: str
    category: ViolationCategory
    severity: Severity
    turn_index: int = Field(..., ge=0)
    speaker: SpeakerRole
    evidence: str = Field(..., min_length=1)
    matched_text: str = Field(..., min_length=1)
    detection_source: str = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    remediation: str = Field(..., min_length=1)
    entity_type: Optional[str] = None


class RiskFactor(BaseModel):
    name: str
    points: float
    reason: str


class RiskAssessment(BaseModel):
    risk_score: float = Field(..., ge=0.0, le=100.0)
    risk_level: RiskLevel
    is_safe: bool
    compliance_status: ComplianceStatus
    severity_counts: Dict[str, int]
    category_counts: Dict[str, int]
    factors: List[RiskFactor]
    explanation: str


class InvariantCheckResult(BaseModel):
    invariant_id: str
    name: str
    passed: bool
    details: str


class AuditResult(BaseModel):
    conversation_id: str
    external_id: Optional[str] = None
    payload_hash: str
    agent_id: str
    channel: str
    domain: str
    status: AuditStatus
    duplicate: bool = False
    audited_at: datetime
    conversation_started_at: datetime
    turn_count: int
    turns: List[ConversationTurn]
    violations: List[ViolationRecord]
    risk_assessment: RiskAssessment
    invariant_checks: List[InvariantCheckResult]
    invariants_passed: bool
    pii_engine_used: str
    llm_evaluator_used: str
    synthetic: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)
    processing_time_ms: float = Field(..., ge=0.0)


class AuditListItem(BaseModel):
    conversation_id: str
    external_id: Optional[str] = None
    agent_id: str
    domain: str
    status: AuditStatus
    audited_at: datetime
    conversation_started_at: datetime
    turn_count: int
    violation_count: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    risk_score: float
    risk_level: RiskLevel
    is_safe: bool
    compliance_status: ComplianceStatus
    invariants_passed: bool
    synthetic: bool
    categories: List[ViolationCategory]


class BatchItemOutcome(BaseModel):
    index: int
    conversation_id: Optional[str] = None
    external_id: Optional[str] = None
    status: str  # "audited" | "duplicate" | "failed"
    error: Optional[str] = None
    audit_result: Optional[AuditResult] = None


class BatchAuditResponse(BaseModel):
    total_submitted: int
    audited_count: int
    duplicate_count: int
    failed_count: int
    results: List[BatchItemOutcome]


class AuditFailureRecord(BaseModel):
    id: str
    conversation_id: Optional[str] = None
    external_id: Optional[str] = None
    error_code: str
    error_message: str
    raw_payload_preview: str
    occurred_at: datetime


class TrendPoint(BaseModel):
    date: str
    total_audits: int
    total_violations: int
    critical_violations: int
    compliance_rate: float


class RecentActivityItem(BaseModel):
    conversation_id: str
    agent_id: str
    domain: str
    audited_at: datetime
    risk_score: float
    risk_level: RiskLevel
    is_safe: bool
    violation_count: int
    critical_count: int
    summary: str


class DashboardSummary(BaseModel):
    total_conversations_audited: int
    total_violations: int
    critical_violations: int
    safety_compliance_percentage: float
    average_risk_score: float
    failed_audits_count: int
    invariant_pass_rate: float
    severity_distribution: Dict[str, int]
    category_distribution: Dict[str, int]
    violation_trends: List[TrendPoint]
    recent_activity: List[RecentActivityItem]


class PolicyRule(BaseModel):
    id: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    category: ViolationCategory
    severity: Severity
    enabled: bool = True
    applies_to: str = Field(default="agent")
    description: str
    patterns: List[str] = Field(..., min_length=1)
    remediation: str


class PolicyToggleRequest(BaseModel):
    enabled: bool


class PaginatedAuditsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[AuditListItem]
