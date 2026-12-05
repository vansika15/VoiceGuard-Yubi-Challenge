"""API v1 router aggregation."""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.v1.endpoints import conversations, dashboard, policies, system

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(conversations.router)
api_v1_router.include_router(dashboard.router)
api_v1_router.include_router(policies.router)
api_v1_router.include_router(system.router)
