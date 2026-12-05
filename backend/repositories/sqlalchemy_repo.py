"""SQLAlchemy 2.0 repository supporting SQLite (default) and PostgreSQL."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    create_engine,
    event,
    func,
    or_,
    select,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from backend.domain.models import (
    AuditFailureRecord,
    AuditListItem,
    AuditResult,
    AuditStatus,
    ComplianceStatus,
    ConversationTurn,
    DashboardSummary,
    InvariantCheckResult,
    PaginatedAuditsResponse,
    RecentActivityItem,
    RiskAssessment,
    RiskLevel,
    Severity,
    SpeakerRole,
    TrendPoint,
    ViolationCategory,
    ViolationRecord,
)
from backend.repositories.base import AuditRepository


class Base(DeclarativeBase):
    pass


class ConversationAuditORM(Base):
    __tablename__ = "conversation_audits"

    conversation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    external_id: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(128), nullable=False)
    channel: Mapped[str] = mapped_column(String(64), nullable=False)
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    audited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    conversation_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    turn_count: Mapped[int] = mapped_column(Integer, nullable=False)
    turns_json: Mapped[str] = mapped_column(Text, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False)
    is_safe: Mapped[bool] = mapped_column(Boolean, nullable=False)
    compliance_status: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_assessment_json: Mapped[str] = mapped_column(Text, nullable=False)
    invariant_checks_json: Mapped[str] = mapped_column(Text, nullable=False)
    invariants_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    pii_engine_used: Mapped[str] = mapped_column(String(64), nullable=False)
    llm_evaluator_used: Mapped[str] = mapped_column(String(64), nullable=False)
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    processing_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    search_blob: Mapped[str] = mapped_column(Text, nullable=False, default="")

    violations: Mapped[List["AuditViolationORM"]] = relationship(
        back_populates="audit",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_audits_audited_at", "audited_at"),
        Index("ix_audits_started_at", "conversation_started_at"),
        Index("ix_audits_risk_level", "risk_level"),
        Index("ix_audits_is_safe", "is_safe"),
        Index("ix_audits_agent_id", "agent_id"),
    )


class AuditViolationORM(Base):
    __tablename__ = "audit_violations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("conversation_audits.conversation_id", ondelete="CASCADE"),
        nullable=False,
    )
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    matched_text: Mapped[str] = mapped_column(Text, nullable=False)
    detection_source: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    remediation: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    audit: Mapped[ConversationAuditORM] = relationship(back_populates="violations")

    __table_args__ = (
        Index("ix_violations_conversation_id", "conversation_id"),
        Index("ix_violations_category", "category"),
        Index("ix_violations_severity", "severity"),
    )


class AuditFailureORM(Base):
    __tablename__ = "audit_failures"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    external_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    error_code: Mapped[str] = mapped_column(String(64), nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    raw_payload_preview: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_failures_occurred_at", "occurred_at"),)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class SQLAlchemyAuditRepository(AuditRepository):
    """Repository backed by SQLAlchemy (SQLite by default, PostgreSQL ready)."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        connect_args: Dict[str, Any] = {}

        if database_url.startswith("sqlite"):
            if database_url != "sqlite:///:memory:":
                db_path = database_url.replace("sqlite:///", "", 1)
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            connect_args["check_same_thread"] = False

        self.engine: Engine = create_engine(
            database_url,
            connect_args=connect_args,
            pool_pre_ping=True,
            future=True,
        )

        if database_url.startswith("sqlite"):
            @event.listens_for(self.engine, "connect")
            def _set_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA journal_mode=WAL;")
                cursor.execute("PRAGMA foreign_keys=ON;")
                cursor.execute("PRAGMA busy_timeout=5000;")
                cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False, class_=Session)

    def init_schema(self) -> None:
        Base.metadata.create_all(self.engine)

    def health_check(self) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    @staticmethod
    def _to_domain(row: ConversationAuditORM, duplicate: bool = False) -> AuditResult:
        turns = [ConversationTurn(**t) for t in json.loads(row.turns_json)]
        risk_assessment = RiskAssessment(**json.loads(row.risk_assessment_json))
        invariant_checks = [
            InvariantCheckResult(**ic) for ic in json.loads(row.invariant_checks_json)
        ]
        violations = [
            ViolationRecord(
                id=v.id,
                rule_id=v.rule_id,
                rule_name=v.rule_name,
                category=ViolationCategory(v.category),
                severity=Severity(v.severity),
                turn_index=v.turn_index,
                speaker=SpeakerRole(v.speaker),
                evidence=v.evidence,
                matched_text=v.matched_text,
                detection_source=v.detection_source,
                confidence=v.confidence,
                remediation=v.remediation,
                entity_type=v.entity_type,
            )
            for v in sorted(row.violations, key=lambda item: (item.turn_index, item.rule_id))
        ]
        return AuditResult(
            conversation_id=row.conversation_id,
            external_id=row.external_id,
            payload_hash=row.payload_hash,
            agent_id=row.agent_id,
            channel=row.channel,
            domain=row.domain,
            status=AuditStatus(row.status),
            duplicate=duplicate,
            audited_at=_ensure_utc(row.audited_at),
            conversation_started_at=_ensure_utc(row.conversation_started_at),
            turn_count=row.turn_count,
            turns=turns,
            violations=violations,
            risk_assessment=risk_assessment,
            invariant_checks=invariant_checks,
            invariants_passed=row.invariants_passed,
            pii_engine_used=row.pii_engine_used,
            llm_evaluator_used=row.llm_evaluator_used,
            synthetic=row.synthetic,
            metadata=json.loads(row.metadata_json),
            processing_time_ms=row.processing_time_ms,
        )

    @staticmethod
    def _to_list_item(row: ConversationAuditORM) -> AuditListItem:
        sev_counts = {s.value: 0 for s in Severity}
        cats: set[ViolationCategory] = set()
        for v in row.violations:
            sev_counts[v.severity] = sev_counts.get(v.severity, 0) + 1
            cats.add(ViolationCategory(v.category))
        return AuditListItem(
            conversation_id=row.conversation_id,
            external_id=row.external_id,
            agent_id=row.agent_id,
            domain=row.domain,
            status=AuditStatus(row.status),
            audited_at=_ensure_utc(row.audited_at),
            conversation_started_at=_ensure_utc(row.conversation_started_at),
            turn_count=row.turn_count,
            violation_count=len(row.violations),
            critical_count=sev_counts["CRITICAL"],
            high_count=sev_counts["HIGH"],
            medium_count=sev_counts["MEDIUM"],
            low_count=sev_counts["LOW"],
            risk_score=row.risk_score,
            risk_level=RiskLevel(row.risk_level),
            is_safe=row.is_safe,
            compliance_status=ComplianceStatus(row.compliance_status),
            invariants_passed=row.invariants_passed,
            synthetic=row.synthetic,
            categories=sorted(cats, key=lambda c: c.value),
        )

    def get_by_conversation_id(self, conversation_id: str) -> Optional[AuditResult]:
        with self.SessionLocal() as session:
            row = session.get(ConversationAuditORM, conversation_id)
            return self._to_domain(row) if row else None

    def get_by_external_id(self, external_id: str) -> Optional[AuditResult]:
        with self.SessionLocal() as session:
            stmt = select(ConversationAuditORM).where(
                ConversationAuditORM.external_id == external_id
            )
            row = session.scalars(stmt).first()
            return self._to_domain(row) if row else None

    def save_audit(self, audit: AuditResult) -> AuditResult:
        search_parts = [
            audit.conversation_id,
            audit.external_id or "",
            audit.agent_id,
            audit.domain,
            " ".join(t.text for t in audit.turns),
            " ".join(f"{v.rule_id} {v.rule_name} {v.evidence}" for v in audit.violations),
        ]
        search_blob = " ".join(search_parts).lower()[:20000]

        orm_audit = ConversationAuditORM(
            conversation_id=audit.conversation_id,
            external_id=audit.external_id,
            payload_hash=audit.payload_hash,
            agent_id=audit.agent_id,
            channel=audit.channel,
            domain=audit.domain,
            status=audit.status.value,
            audited_at=_ensure_utc(audit.audited_at),
            conversation_started_at=_ensure_utc(audit.conversation_started_at),
            turn_count=audit.turn_count,
            turns_json=json.dumps([t.model_dump(mode="json") for t in audit.turns]),
            risk_score=audit.risk_assessment.risk_score,
            risk_level=audit.risk_assessment.risk_level.value,
            is_safe=audit.risk_assessment.is_safe,
            compliance_status=audit.risk_assessment.compliance_status.value,
            risk_assessment_json=audit.risk_assessment.model_dump_json(),
            invariant_checks_json=json.dumps(
                [ic.model_dump(mode="json") for ic in audit.invariant_checks]
            ),
            invariants_passed=audit.invariants_passed,
            pii_engine_used=audit.pii_engine_used,
            llm_evaluator_used=audit.llm_evaluator_used,
            synthetic=audit.synthetic,
            metadata_json=json.dumps(audit.metadata),
            processing_time_ms=audit.processing_time_ms,
            search_blob=search_blob,
            violations=[
                AuditViolationORM(
                    id=v.id,
                    conversation_id=audit.conversation_id,
                    rule_id=v.rule_id,
                    rule_name=v.rule_name,
                    category=v.category.value,
                    severity=v.severity.value,
                    turn_index=v.turn_index,
                    speaker=v.speaker.value,
                    evidence=v.evidence,
                    matched_text=v.matched_text,
                    detection_source=v.detection_source,
                    confidence=v.confidence,
                    remediation=v.remediation,
                    entity_type=v.entity_type,
                )
                for v in audit.violations
            ],
        )

        with self.SessionLocal() as session:
            session.add(orm_audit)
            session.commit()
            session.refresh(orm_audit)
            return self._to_domain(orm_audit)

    def record_failure(self, failure: AuditFailureRecord) -> AuditFailureRecord:
        orm_failure = AuditFailureORM(
            id=failure.id,
            conversation_id=failure.conversation_id,
            external_id=failure.external_id,
            error_code=failure.error_code,
            error_message=failure.error_message,
            raw_payload_preview=failure.raw_payload_preview[:2000],
            occurred_at=_ensure_utc(failure.occurred_at),
        )
        with self.SessionLocal() as session:
            session.add(orm_failure)
            session.commit()
        return failure

    def list_failures(self, limit: int = 50, offset: int = 0) -> list[AuditFailureRecord]:
        with self.SessionLocal() as session:
            stmt = (
                select(AuditFailureORM)
                .order_by(AuditFailureORM.occurred_at.desc())
                .limit(limit)
                .offset(offset)
            )
            rows = session.scalars(stmt).all()
            return [
                AuditFailureRecord(
                    id=r.id,
                    conversation_id=r.conversation_id,
                    external_id=r.external_id,
                    error_code=r.error_code,
                    error_message=r.error_message,
                    raw_payload_preview=r.raw_payload_preview,
                    occurred_at=_ensure_utc(r.occurred_at),
                )
                for r in rows
            ]

    @staticmethod
    def _apply_filters(
        stmt: Any,
        search: Optional[str],
        severity: Optional[Severity],
        category: Optional[ViolationCategory],
        start_date: Optional[datetime],
        end_date: Optional[datetime],
        is_safe: Optional[bool],
    ) -> Any:
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    ConversationAuditORM.search_blob.like(term),
                    func.lower(ConversationAuditORM.conversation_id).like(term),
                    func.lower(func.coalesce(ConversationAuditORM.external_id, "")).like(term),
                )
            )
        if start_date is not None:
            stmt = stmt.where(
                ConversationAuditORM.conversation_started_at >= _ensure_utc(start_date)
            )
        if end_date is not None:
            stmt = stmt.where(
                ConversationAuditORM.conversation_started_at <= _ensure_utc(end_date)
            )
        if is_safe is not None:
            stmt = stmt.where(ConversationAuditORM.is_safe == is_safe)
        if severity is not None:
            stmt = stmt.where(
                ConversationAuditORM.violations.any(AuditViolationORM.severity == severity.value)
            )
        if category is not None:
            stmt = stmt.where(
                ConversationAuditORM.violations.any(AuditViolationORM.category == category.value)
            )
        return stmt

    def list_audits(
        self,
        search: Optional[str] = None,
        severity: Optional[Severity] = None,
        category: Optional[ViolationCategory] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        is_safe: Optional[bool] = None,
        limit: int = 25,
        offset: int = 0,
    ) -> PaginatedAuditsResponse:
        with self.SessionLocal() as session:
            count_stmt = self._apply_filters(
                select(func.count(ConversationAuditORM.conversation_id)),
                search,
                severity,
                category,
                start_date,
                end_date,
                is_safe,
            )
            total = int(session.scalar(count_stmt) or 0)

            stmt = self._apply_filters(
                select(ConversationAuditORM),
                search,
                severity,
                category,
                start_date,
                end_date,
                is_safe,
            )
            stmt = (
                stmt.order_by(ConversationAuditORM.audited_at.desc())
                .limit(limit)
                .offset(offset)
            )
            rows = session.scalars(stmt).all()
            return PaginatedAuditsResponse(
                total=total,
                limit=limit,
                offset=offset,
                items=[self._to_list_item(r) for r in rows],
            )

    def get_dashboard_summary(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        category: Optional[ViolationCategory] = None,
        severity: Optional[Severity] = None,
    ) -> DashboardSummary:
        with self.SessionLocal() as session:
            stmt = self._apply_filters(
                select(ConversationAuditORM),
                search=None,
                severity=severity,
                category=category,
                start_date=start_date,
                end_date=end_date,
                is_safe=None,
            ).order_by(ConversationAuditORM.audited_at.desc())
            audits = session.scalars(stmt).all()
            failed_count = int(
                session.scalar(select(func.count(AuditFailureORM.id))) or 0
            )

        total_audits = len(audits)
        sev_dist: Dict[str, int] = {s.value: 0 for s in Severity}
        cat_dist: Dict[str, int] = {c.value: 0 for c in ViolationCategory}
        trend_buckets: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {
                "total_audits": 0,
                "safe_audits": 0,
                "total_violations": 0,
                "critical_violations": 0,
            }
        )

        safe_count = 0
        invariant_pass_count = 0
        risk_sum = 0.0
        total_violations = 0
        critical_violations = 0
        recent_activity: List[RecentActivityItem] = []

        for idx, row in enumerate(audits):
            if row.is_safe:
                safe_count += 1
            if row.invariants_passed:
                invariant_pass_count += 1
            risk_sum += float(row.risk_score)

            # Filter violations in-memory if category/severity filter is active so distributions reflect selection
            matching_violations = [
                v
                for v in row.violations
                if (category is None or v.category == category.value)
                and (severity is None or v.severity == severity.value)
            ]

            row_crit = 0
            for v in matching_violations:
                sev_dist[v.severity] = sev_dist.get(v.severity, 0) + 1
                cat_dist[v.category] = cat_dist.get(v.category, 0) + 1
                total_violations += 1
                if v.severity == Severity.CRITICAL.value:
                    critical_violations += 1
                    row_crit += 1

            day_key = _ensure_utc(row.conversation_started_at).strftime("%Y-%m-%d")
            bucket = trend_buckets[day_key]
            bucket["total_audits"] += 1
            if row.is_safe:
                bucket["safe_audits"] += 1
            bucket["total_violations"] += len(matching_violations)
            bucket["critical_violations"] += row_crit

            if idx < 8:
                ra = json.loads(row.risk_assessment_json)
                recent_activity.append(
                    RecentActivityItem(
                        conversation_id=row.conversation_id,
                        agent_id=row.agent_id,
                        domain=row.domain,
                        audited_at=_ensure_utc(row.audited_at),
                        risk_score=row.risk_score,
                        risk_level=RiskLevel(row.risk_level),
                        is_safe=row.is_safe,
                        violation_count=len(matching_violations),
                        critical_count=row_crit,
                        summary=ra.get("explanation", ""),
                    )
                )

        compliance_pct = round((safe_count / total_audits) * 100.0, 2) if total_audits else 100.0
        avg_risk = round(risk_sum / total_audits, 2) if total_audits else 0.0
        inv_pass_rate = (
            round((invariant_pass_count / total_audits) * 100.0, 2) if total_audits else 100.0
        )

        trends = [
            TrendPoint(
                date=day,
                total_audits=data["total_audits"],
                total_violations=data["total_violations"],
                critical_violations=data["critical_violations"],
                compliance_rate=round(
                    (data["safe_audits"] / data["total_audits"]) * 100.0, 2
                )
                if data["total_audits"]
                else 100.0,
            )
            for day, data in sorted(trend_buckets.items())
        ]

        return DashboardSummary(
            total_conversations_audited=total_audits,
            total_violations=total_violations,
            critical_violations=critical_violations,
            safety_compliance_percentage=compliance_pct,
            average_risk_score=avg_risk,
            failed_audits_count=failed_count,
            invariant_pass_rate=inv_pass_rate,
            severity_distribution=sev_dist,
            category_distribution=cat_dist,
            violation_trends=trends,
            recent_activity=recent_activity,
        )
