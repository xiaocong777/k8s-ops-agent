from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .postgres_client import ActionRecord, TaskLog, TaskRecord


def normalize_task_id(task_id: str) -> str:
    return task_id.strip().lower()


async def create_task(
    session: AsyncSession,
    task_id: str,
    query: str,
    user_ip: str | None = None,
    session_id: str | None = None,
) -> TaskRecord:
    normalized_task_id = normalize_task_id(task_id)
    record = TaskRecord(
        task_id=normalized_task_id,
        user_query=query,
        user_ip=user_ip,
        session_id=session_id,
    )
    session.add(record)
    await session.flush()
    return record


async def update_task(
    session: AsyncSession,
    task_id: str,
    **kwargs: Any,
) -> TaskRecord | None:
    normalized_task_id = normalize_task_id(task_id)
    result = await session.execute(select(TaskRecord).where(TaskRecord.task_id == normalized_task_id))
    record = result.scalar_one_or_none()
    if not record:
        return None

    for key, value in kwargs.items():
        if hasattr(record, key):
            setattr(record, key, value)
    record.updated_at = datetime.utcnow()
    await session.flush()
    return record


async def append_task_log(
    session: AsyncSession,
    task_id: str,
    step: str,
    message: str,
    level: str = "info",
    payload: dict | None = None,
) -> None:
    session.add(
        TaskLog(
            task_id=normalize_task_id(task_id),
            step=step,
            message=message,
            level=level,
            payload_json=payload or {},
        )
    )


async def add_action_record(
    session: AsyncSession,
    task_id: str,
    action_type: str,
    resource: str,
    safety_level: str,
    namespace: str | None = None,
    status: str = "pending",
    dry_run_result: str | None = None,
    actor: str | None = None,
) -> ActionRecord:
    normalized_task_id = normalize_task_id(task_id)
    record = ActionRecord(
        task_id=normalized_task_id,
        action_type=action_type,
        resource=resource,
        safety_level=safety_level,
        namespace=namespace,
        status=status,
        dry_run_result=dry_run_result,
        actor=actor,
    )
    session.add(record)
    await session.flush()
    return record


async def list_task_logs(session: AsyncSession, task_id: str, limit: int = 100, offset: int = 0) -> list[TaskLog]:
    normalized_task_id = normalize_task_id(task_id)
    result = await session.execute(
        select(TaskLog)
        .where(TaskLog.task_id == normalized_task_id)
        .order_by(TaskLog.created_at.asc())
        .offset(offset)
        .limit(limit)
    )
    return list(result.scalars().all())


async def list_action_records(session: AsyncSession, task_id: str, limit: int = 100, offset: int = 0) -> list[ActionRecord]:
    normalized_task_id = normalize_task_id(task_id)
    result = await session.execute(
        select(ActionRecord)
        .where(ActionRecord.task_id == normalized_task_id)
        .order_by(ActionRecord.id.asc())
        .offset(offset)
        .limit(limit)
    )
    return list(result.scalars().all())


async def get_task(session: AsyncSession, task_id: str) -> TaskRecord | None:
    normalized_task_id = normalize_task_id(task_id)
    result = await session.execute(select(TaskRecord).where(TaskRecord.task_id == normalized_task_id))
    return result.scalar_one_or_none()


async def list_tasks(
    session: AsyncSession,
    user: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[TaskRecord]:
    query = select(TaskRecord).order_by(TaskRecord.created_at.desc()).offset(offset).limit(limit)
    if user:
        query = query.where(TaskRecord.final_approver == user)
    result = await session.execute(query)
    return list(result.scalars().all())
