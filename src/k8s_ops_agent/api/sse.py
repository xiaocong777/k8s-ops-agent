from __future__ import annotations

import json
from typing import Any, AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from k8s_ops_agent.infrastructure.audit_logger import normalize_task_id
from k8s_ops_agent.infrastructure.redis_client import task_event_stream

sse_router = APIRouter(prefix="/api/v1")


def _format_sse(event: dict[str, Any], event_name: str = "task_event") -> str:
    return f"event: {event_name}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"


@sse_router.get("/stream/{task_id}")
async def stream_task_events(task_id: str) -> StreamingResponse:
    task_id = normalize_task_id(task_id)

    async def generator() -> AsyncIterator[str]:
        yield _format_sse({"task_id": task_id, "message": "stream ready"}, event_name="ready")
        async with task_event_stream(task_id) as event_iter:
            async for event in event_iter:
                yield _format_sse(event)

    return StreamingResponse(generator(), media_type="text/event-stream")
