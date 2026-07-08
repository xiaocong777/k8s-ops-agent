from __future__ import annotations

import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from k8s_ops_agent.infrastructure.audit_logger import normalize_task_id
from k8s_ops_agent.infrastructure.redis_client import task_event_stream

ws_router = APIRouter()


@ws_router.websocket("/ws/v1/stream/{task_id}")
async def stream_events(websocket: WebSocket, task_id: str) -> None:
    task_id = normalize_task_id(task_id)
    await websocket.accept()
    try:
        async with task_event_stream(task_id) as event_iter:
            async for event in event_iter:
                await websocket.send_text(json.dumps(event))
    except WebSocketDisconnect:
        return
