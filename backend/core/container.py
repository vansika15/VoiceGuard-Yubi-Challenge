"""Application service container and dependency injection helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi import Request

from backend.core.config import Settings, get_settings
from backend.repositories.base import AuditRepository
from backend.repositories.sqlalchemy_repo import SQLAlchemyAuditRepository
from backend.services.audit_pipeline import AuditPipeline
from backend.services.invariant_verifier import InvariantVerifier
from backend.services.llm_evaluator import BaseLLMEvaluator, build_llm_evaluator
from backend.services.pii_detector import PIIDetector
from backend.services.policy_engine import PolicyEngine
from backend.services.risk_scorer import RiskScorer


@dataclass
class ServiceContainer:
    settings: Settings
    repository: AuditRepository
    pii_detector: PIIDetector
    policy_engine: PolicyEngine
    llm_evaluator: BaseLLMEvaluator
    llm_active: bool
    risk_scorer: RiskScorer
    invariant_verifier: InvariantVerifier
    pipeline: AuditPipeline


def create_container(
    settings: Optional[Settings] = None,
    database_url_override: Optional[str] = None,
) -> ServiceContainer:
    """Build and wire all VoiceGuard services."""
    cfg = settings or get_settings()
    db_url = database_url_override or cfg.database_url

    repository = SQLAlchemyAuditRepository(db_url)
    repository.init_schema()

    pii_detector = PIIDetector(
        enable_presidio=cfg.enable_presidio,
        score_threshold=cfg.presidio_score_threshold,
    )
    policy_engine = PolicyEngine(cfg.policy_config_path)
    llm_evaluator, llm_active = build_llm_evaluator(
        llm_enabled=cfg.llm_enabled,
        api_key=cfg.llm_api_key,
        model=cfg.llm_model,
        base_url=cfg.llm_base_url,
        timeout_seconds=cfg.llm_timeout_seconds,
    )
    risk_scorer = RiskScorer()
    invariant_verifier = InvariantVerifier()
    pipeline = AuditPipeline(
        repository=repository,
        pii_detector=pii_detector,
        policy_engine=policy_engine,
        llm_evaluator=llm_evaluator,
        risk_scorer=risk_scorer,
        invariant_verifier=invariant_verifier,
    )

    return ServiceContainer(
        settings=cfg,
        repository=repository,
        pii_detector=pii_detector,
        policy_engine=policy_engine,
        llm_evaluator=llm_evaluator,
        llm_active=llm_active,
        risk_scorer=risk_scorer,
        invariant_verifier=invariant_verifier,
        pipeline=pipeline,
    )


def get_container(request: Request) -> ServiceContainer:
    """FastAPI dependency to retrieve the application service container."""
    return request.app.state.container
