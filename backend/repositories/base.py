"""Repository abstraction supporting SQLite (local) and PostgreSQL (production)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

from backend.domain.models import (
    AuditFailureRecord,
    AuditResult,
    DashboardSummary,
    PaginatedAuditsResponse,
    Severity,
    ViolationCategory,
)


class AuditRepository(ABC):
    """Persistence contract for VoiceGuard audit records and failures."""

    @abstractmethod
    def init_schema(self) -> None:
        """Create tables and indexes if they do not exist."""

    @abstractmethod
    def health_check(self) -> bool:
        """Verify database connectivity."""

    @abstractmethod
    def get_by_conversation_id(self, conversation_id: str) -> Optional[AuditResult]:
        """Fetch an audit result by its unique conversation ID."""

    @abstractmethod
    def get_by_external_id(self, external_id: str) -> Optional[AuditResult]:
        """Fetch an audit result by caller-supplied external ID."""

    @abstractmethod
    def save_audit(self, audit: AuditResult) -> AuditResult:
        """Persist a completed audit result and its violations."""

    @abstractmethod
    def record_failure(self, failure: AuditFailureRecord) -> AuditFailureRecord:
        """Persist a failed ingestion/audit attempt for invariant observability."""

    @abstractmethod
    def list_failures(self, limit: int = 50, offset: int = 0) -> list[AuditFailureRecord]:
        """Return recent audit processing failures."""

    @abstractmethod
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
        """Query audit records with enterprise filters and pagination."""

    @abstractmethod
    def get_dashboard_summary(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        category: Optional[ViolationCategory] = None,
        severity: Optional[Severity] = None,
    ) -> DashboardSummary:
        """Compute aggregated KPIs, trends, distributions, and recent activity."""
