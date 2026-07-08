from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    task_id: str
    status: str


class StatusResponse(BaseModel):
    task_id: str
    status: str
    route_decision: str | None = None
    progress: str | None = None
    updated_at: datetime | None = None
    needs_human_input: bool = False
    halt_reason: str | None = None


class ApprovalRequest(BaseModel):
    approve: bool
    acknowledge_risk: bool = False
    reason: str | None = None


class ApprovalResponse(BaseModel):
    task_id: str
    status: str


class TaskLogItem(BaseModel):
    step: str
    level: str
    message: str
    payload: dict | None = None
    created_at: datetime


class LogsResponse(BaseModel):
    task_id: str
    total: int
    items: list[TaskLogItem]
