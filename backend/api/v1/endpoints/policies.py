"""Policy rules management endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends

from backend.core.container import ServiceContainer, get_container
from backend.domain.models import PolicyRule, PolicyToggleRequest

router = APIRouter(tags=["Policies"])


@router.get(
    "/policies",
    response_model=List[PolicyRule],
    summary="List all configurable policy and safety verification rules",
)
def list_policies(container: ServiceContainer = Depends(get_container)) -> List[PolicyRule]:
    return container.policy_engine.list_rules()


@router.patch(
    "/policies/{rule_id}",
    response_model=PolicyRule,
    summary="Enable or disable a policy rule at runtime",
)
def toggle_policy_rule(
    rule_id: str,
    body: PolicyToggleRequest,
    container: ServiceContainer = Depends(get_container),
) -> PolicyRule:
    return container.policy_engine.set_rule_enabled(rule_id, body.enabled)


@router.post(
    "/policies",
    response_model=PolicyRule,
    summary="Create or update a configurable policy rule",
)
def upsert_policy_rule(
    rule: PolicyRule,
    container: ServiceContainer = Depends(get_container),
) -> PolicyRule:
    return container.policy_engine.add_or_update_rule(rule)


@router.post(
    "/policies/reload",
    response_model=List[PolicyRule],
    summary="Reload policy rules from YAML configuration",
)
def reload_policies(container: ServiceContainer = Depends(get_container)) -> List[PolicyRule]:
    container.policy_engine.load_rules()
    return container.policy_engine.list_rules()
