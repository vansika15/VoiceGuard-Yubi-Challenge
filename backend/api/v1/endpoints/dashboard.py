"""Dashboard analytics endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query

from backend.core.container import ServiceContainer, get_container
from backend.domain.models import DashboardSummary, Severity, ViolationCategory

router = APIRouter(tags=["Dashboard"])


@router.get(
    "/dashboard/summary",
    response_model=DashboardSummary,
    summary="Get aggregated safety KPIs, trends, distributions, and recent activity",
)
def get_dashboard_summary(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    category: Optional[ViolationCategory] = Query(default=None),
    severity: Optional[Severity] = Query(default=None),
    container: ServiceContainer = Depends(get_container),
) -> DashboardSummary:
    return container.repository.get_dashboard_summary(
        start_date=start_date,
        end_date=end_date,
        category=category,
        severity=severity,
    )
