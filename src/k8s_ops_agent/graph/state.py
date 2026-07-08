from __future__ import annotations

from typing import Literal, Optional, TypedDict


class AgentState(TypedDict, total=False):
    user_query: str
    session_id: str
    route_decision: Literal["chat", "diagnose", "execute"]
    route_reason: str
    messages: list[str]
    diagnosis: str
    suggested_actions: list[dict]
    execution_plan: list[dict]
    execution_results: list[dict]
    verification_status: Literal["pending", "success", "partial", "failed", "halted"]
    rollback_actions: list[dict]
    retry_count: int
    max_retries: int
    is_halted: bool
    halt_reason: Optional[str]
    task_id: str
    user_ip: str
    execution_timeline: list[dict]
    approval_token: Optional[str]
    error: Optional[str]
    needs_human_input: bool
    human_approval: Optional[Literal["approved", "rejected", "timeout"]]
