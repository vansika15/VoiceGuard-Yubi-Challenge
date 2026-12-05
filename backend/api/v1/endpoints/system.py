"""System health, diagnostics, and scale architecture metadata endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends

from backend.core.container import ServiceContainer, get_container

router = APIRouter(tags=["System"])


@router.get("/health", summary="Health and dependency readiness check")
def health_check(container: ServiceContainer = Depends(get_container)) -> Dict[str, Any]:
    db_ok = container.repository.health_check()
    db_backend = (
        "sqlite"
        if container.settings.database_url.startswith("sqlite")
        else "postgresql"
    )
    return {
        "status": "healthy" if db_ok else "degraded",
        "service": container.settings.app_name,
        "version": container.settings.app_version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": {
            "connected": db_ok,
            "backend": db_backend,
        },
        "engines": {
            "pii_detector": container.pii_detector.engine_name,
            "policy_rules_loaded": len(container.policy_engine.list_rules()),
            "llm_evaluator": container.llm_evaluator.evaluator_name,
            "llm_enabled": container.llm_active,
        },
    }


@router.get("/architecture", summary="Workload scaling specification for 100,000 daily calls")
def architecture_spec(container: ServiceContainer = Depends(get_container)) -> Dict[str, Any]:
    return {
        "target_daily_calls": 100000,
        "average_rps": 1.16,
        "estimated_peak_rps_6x": 6.94,
        "active_storage_backend": (
            "SQLite (WAL mode)"
            if container.settings.database_url.startswith("sqlite")
            else "PostgreSQL"
        ),
        "repository_abstraction": "AuditRepository -> SQLAlchemyAuditRepository (SQLite / PostgreSQL)",
        "pii_engine": container.pii_detector.engine_name,
        "invariants_enforced": [
            "INV-001: Mandatory Audit Completeness",
            "INV-002: Critical Privacy Non-Safe Guarantee",
            "INV-003: Violation Evidence & Remediation Completeness",
            "INV-004: Score-Safety Monotonicity",
            "INV-005: Idempotent Payload Hash Integrity",
        ],
    }
