"""FastAPI application entry point for VoiceGuard."""

from __future__ import annotations

import json
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api.v1.router import api_v1_router
from backend.core.config import PROJECT_ROOT, Settings, get_settings
from backend.core.container import ServiceContainer, create_container
from backend.core.logging import configure_logging, request_id_ctx
from backend.domain.exceptions import VoiceGuardError
from backend.domain.models import AuditFailureRecord

logger = logging.getLogger(__name__)


def _seed_if_empty(container: ServiceContainer) -> None:
    """Seed the synthetic demo dataset once if the database has zero audit records."""
    existing = container.repository.list_audits(limit=1, offset=0)
    if existing.total > 0:
        return
    sample_path = PROJECT_ROOT / "sample_data" / "synthetic_conversations.json"
    if not sample_path.exists():
        return
    try:
        raw = json.loads(sample_path.read_text(encoding="utf-8"))
        conversations = raw.get("conversations", raw) if isinstance(raw, dict) else raw
        summary = container.pipeline.audit_batch(conversations)
        logger.info(
            "Seeded %d synthetic conversations on initial startup (failed=%d).",
            summary.audited_count,
            summary.failed_count,
        )
    except Exception as exc:
        logger.warning("Startup synthetic seeding skipped: %s", exc)


def create_app(
    database_url_override: Optional[str] = None,
    auto_seed: Optional[bool] = None,
) -> FastAPI:
    """Application factory for VoiceGuard API."""
    settings: Settings = get_settings()
    configure_logging(settings.log_level)

    should_auto_seed = (
        auto_seed
        if auto_seed is not None
        else os.getenv("VOICEGUARD_AUTO_SEED", "true").lower() == "true"
    )

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        if not hasattr(app_instance.state, "container"):
            app_instance.state.container = create_container(
                settings=settings,
                database_url_override=database_url_override,
            )
        if should_auto_seed:
            _seed_if_empty(app_instance.state.container)
        logger.info(
            "VoiceGuard started (pii=%s, llm=%s)",
            app_instance.state.container.pii_detector.engine_name,
            app_instance.state.container.llm_evaluator.evaluator_name,
        )
        yield
        logger.info("VoiceGuard shutting down.")

    app = FastAPI(
        title="VoiceGuard — AI Voice Agent Safety & Invariant Verification",
        version=settings.app_version,
        description=(
            "Enterprise framework to audit AI voice-agent conversations, detect PII leakage "
            "and policy violations, enforce formal safety invariants, and produce explainable risk reports."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_ctx.reset(token)

    @app.exception_handler(VoiceGuardError)
    async def voiceguard_exception_handler(_request: Request, exc: VoiceGuardError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error_code": exc.error_code,
                "message": exc.message,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        # Record malformed ingestion attempts for invariant observability (INV: failed processing recorded)
        if request.url.path.startswith("/api/v1/conversations/audit") and hasattr(
            request.app.state, "container"
        ):
            try:
                body_bytes = await request.body()
                preview = body_bytes.decode("utf-8", errors="replace")[:2000]
                request.app.state.container.repository.record_failure(
                    AuditFailureRecord(
                        id=f"fail-{uuid.uuid4().hex[:10]}",
                        conversation_id=None,
                        external_id=None,
                        error_code="INGESTION_VALIDATION_ERROR",
                        error_message=str(exc.errors()[:3]),
                        raw_payload_preview=preview,
                        occurred_at=datetime.now(timezone.utc),
                    )
                )
            except Exception:
                pass
        return JSONResponse(
            status_code=422,
            content={
                "error_code": "VALIDATION_ERROR",
                "message": "Request payload failed schema validation.",
                "details": exc.errors(),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected internal error occurred.",
            },
        )

    app.include_router(api_v1_router)

    @app.get("/health", tags=["System"], summary="Root health probe")
    def root_health(request: Request):
        container: ServiceContainer = request.app.state.container
        db_ok = container.repository.health_check()
        return {
            "status": "healthy" if db_ok else "degraded",
            "service": settings.app_name,
            "version": settings.app_version,
            "database_connected": db_ok,
        }

    # Serve built React frontend in production/Docker if available
    dist_dir: Path = PROJECT_ROOT / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            candidate = dist_dir / full_path
            if full_path and candidate.exists() and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
