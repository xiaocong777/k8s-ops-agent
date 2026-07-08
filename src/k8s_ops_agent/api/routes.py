from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, Request

from k8s_ops_agent.api.schemas import (
    ApprovalRequest,
    ApprovalResponse,
    ChatRequest,
    ChatResponse,
    LogsResponse,
    StatusResponse,
)
from k8s_ops_agent.celery_app import celery_app
from k8s_ops_agent.config import Settings
from k8s_ops_agent.infrastructure.audit_logger import (
    append_task_log,
    create_task,
    get_task,
    list_task_logs,
    normalize_task_id,
    update_task,
)
from k8s_ops_agent.infrastructure.cluster_registry import list_clusters
from k8s_ops_agent.infrastructure.postgres_client import get_session, init_db

router = APIRouter(prefix="/api/v1")
settings = Settings()


@router.post("/chat", response_model=ChatResponse)
async def create_chat(req: ChatRequest, request: Request) -> ChatResponse:
    await init_db()
    task_id = str(uuid.uuid4())
    client_host = request.client.host if request.client else None
    async with get_session() as session:
        await create_task(session, task_id=task_id, query=req.query, user_ip=client_host, session_id=req.session_id)
        await append_task_log(session, task_id, "init", "task accepted")
    try:
        celery_app.send_task(
            "k8s_ops_agent.process_task",
            args=[task_id, req.query, client_host, req.session_id],
            ignore_result=True,
        )
    except Exception as exc:
        async with get_session() as session:
            await update_task(session, task_id, error_summary=f"task broker unavailable: {exc}")
    return ChatResponse(task_id=task_id, status="pending")


@router.get("/status/{task_id}", response_model=StatusResponse)
async def get_status(task_id: str) -> StatusResponse:
    task_id = normalize_task_id(task_id)
    await init_db()
    async with get_session() as session:
        record = await get_task(session, task_id)
    if not record:
        raise HTTPException(status_code=404, detail="task not found")

    state = record.state_json or {}
    return StatusResponse(
        task_id=record.task_id,
        status=record.status,
        route_decision=record.route_decision,
        progress=(state or {}).get("verification_status"),
        updated_at=record.updated_at,
        needs_human_input=(state or {}).get("needs_human_input", False),
        halt_reason=record.halt_reason,
    )


@router.get("/logs/{task_id}", response_model=LogsResponse)
async def get_logs(task_id: str, limit: int = 100, offset: int = 0) -> LogsResponse:
    task_id = normalize_task_id(task_id)
    await init_db()
    async with get_session() as session:
        logs = await list_task_logs(session, task_id=task_id, limit=limit, offset=offset)
        total = len(logs)
        items = [
            {
                "step": log.step,
                "level": log.level,
                "message": log.message,
                "payload": log.payload_json,
                "created_at": log.created_at,
            }
            for log in logs
        ]
        return LogsResponse(task_id=task_id, total=total, items=items)


@router.post("/approve/{task_id}", response_model=ApprovalResponse)
async def approve(task_id: str, req: ApprovalRequest) -> ApprovalResponse:
    task_id = normalize_task_id(task_id)
    await init_db()
    if not req.approve and req.acknowledge_risk is False and req.reason is None:
        raise HTTPException(status_code=400, detail="reject request needs explicit reason or acknowledgement")
    try:
        celery_app.send_task(
            "k8s_ops_agent.resume_task",
            args=[task_id, req.approve, req.reason],
            ignore_result=True,
        )
    except Exception as exc:
        async with get_session() as session:
            await update_task(session, task_id, error_summary=f"task broker unavailable: {exc}")
    return ApprovalResponse(task_id=task_id, status="accepted")


@router.post("/cancel/{task_id}")
async def cancel(task_id: str) -> dict[str, str]:
    task_id = normalize_task_id(task_id)
    await init_db()
    async with get_session() as session:
        from k8s_ops_agent.infrastructure.audit_logger import get_task, update_task

        record = await get_task(session, task_id)
        if not record:
            raise HTTPException(status_code=404, detail="task not found")
        if record.status not in {"pending", "active", "waiting_approval"}:
            raise HTTPException(status_code=409, detail="cannot cancel this task")
        await update_task(session, task_id, status="cancelled", error_summary="cancelled by user")
    return {"status": "cancelled", "task_id": task_id}


@router.get("/history")
async def history(limit: int = 20, offset: int = 0) -> list[dict]:
    await init_db()
    from k8s_ops_agent.infrastructure.audit_logger import list_tasks

    async with get_session() as session:
        records = await list_tasks(session, limit=limit, offset=offset)
    return [
        {
            "task_id": rec.task_id,
            "status": rec.status,
            "route_decision": rec.route_decision,
            "query": rec.user_query,
            "created_at": rec.created_at,
            "updated_at": rec.updated_at,
            "risk_level": rec.risk_level,
        }
        for rec in records
    ]


@router.get("/cluster/overview")
async def cluster_overview() -> dict[str, str | int]:
    return {"pods": 0, "nodes": 0, "deployments": 0, "alerting": 0}


@router.get("/cluster/switcher")
async def cluster_switcher() -> dict[str, list[dict[str, str | bool | None]]]:
    return {"clusters": list_clusters(settings)}
