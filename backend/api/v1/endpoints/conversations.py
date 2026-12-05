"""Conversation ingestion and audit retrieval endpoints."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, Query, status

from backend.core.config import PROJECT_ROOT
from backend.core.container import ServiceContainer, get_container
from backend.domain.exceptions import AuditNotFoundError
from backend.domain.models import (
    AuditFailureRecord,
    AuditResult,
    BatchAuditResponse,
    BatchIngestRequest,
    ConversationIngestRequest,
    PaginatedAuditsResponse,
    Severity,
    ViolationCategory,
)

router = APIRouter(tags=["Conversations & Audits"])


@router.post(
    "/conversations/audit",
    response_model=AuditResult,
    status_code=status.HTTP_200_OK,
    summary="Audit a single AI voice-agent conversation",
)
def audit_single_conversation(
    payload: ConversationIngestRequest,
    container: ServiceContainer = Depends(get_container),
) -> AuditResult:
    """Validate, verify safety/PII/policies, check invariants, and persist a conversation audit."""
    return container.pipeline.audit_conversation(payload)


@router.post(
    "/conversations/audit/batch",
    response_model=BatchAuditResponse,
    status_code=status.HTTP_200_OK,
    summary="Batch audit multiple conversations from JSON",
)
def audit_batch_conversations(
    payload: BatchIngestRequest,
    container: ServiceContainer = Depends(get_container),
) -> BatchAuditResponse:
    """Ingest and audit a JSON batch of conversations; invalid items are isolated and recorded."""
    return container.pipeline.audit_batch(payload.conversations)


@router.post(
    "/conversations/seed-synthetic",
    response_model=BatchAuditResponse,
    status_code=status.HTTP_200_OK,
    summary="Load and audit the built-in synthetic conversation dataset",
)
def seed_synthetic_dataset(
    container: ServiceContainer = Depends(get_container),
) -> BatchAuditResponse:
    """Audit the bundled synthetic dataset safely (idempotent across repeated calls)."""
    sample_path: Path = PROJECT_ROOT / "sample_data" / "synthetic_conversations.json"
    if not sample_path.exists():
        raise FileNotFoundError(f"Synthetic dataset not found at {sample_path}")
    raw = json.loads(sample_path.read_text(encoding="utf-8"))
    conversations = raw.get("conversations", raw) if isinstance(raw, dict) else raw
    return container.pipeline.audit_batch(conversations)


@router.get(
    "/conversations",
    response_model=PaginatedAuditsResponse,
    summary="Search and filter audited conversations",
)
def list_audited_conversations(
    q: Optional[str] = Query(default=None, description="Search by ID, agent, domain, or transcript text"),
    severity: Optional[Severity] = Query(default=None, description="Filter by violation severity"),
    category: Optional[ViolationCategory] = Query(default=None, description="Filter by violation category"),
    start_date: Optional[datetime] = Query(default=None, description="Filter conversations started >= ISO timestamp"),
    end_date: Optional[datetime] = Query(default=None, description="Filter conversations started <= ISO timestamp"),
    is_safe: Optional[bool] = Query(default=None, description="Filter by safe status"),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    container: ServiceContainer = Depends(get_container),
) -> PaginatedAuditsResponse:
    return container.repository.list_audits(
        search=q,
        severity=severity,
        category=category,
        start_date=start_date,
        end_date=end_date,
        is_safe=is_safe,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=AuditResult,
    summary="Get detailed explainable audit report for a conversation",
)
def get_conversation_audit(
    conversation_id: str,
    container: ServiceContainer = Depends(get_container),
) -> AuditResult:
    audit = container.repository.get_by_conversation_id(conversation_id)
    if audit is None:
        raise AuditNotFoundError(conversation_id)
    return audit


@router.get(
    "/failures",
    response_model=list[AuditFailureRecord],
    summary="List recorded audit processing and validation failures",
)
def list_audit_failures(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    container: ServiceContainer = Depends(get_container),
) -> list[AuditFailureRecord]:
    return container.repository.list_failures(limit=limit, offset=offset)
