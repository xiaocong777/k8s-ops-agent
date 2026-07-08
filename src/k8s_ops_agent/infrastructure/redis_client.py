from __future__ import annotations

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import AsyncGenerator, Any, AsyncIterator

import redis.asyncio as redis

from k8s_ops_agent.config import Settings


settings = Settings()
_redis: redis.Redis | None = None


def _get_client() -> redis.Redis | None:
    global _redis
    if _redis is not None:
        return _redis
    try:
        _redis = redis.from_url(settings.redis_url, decode_responses=True)
        return _redis
    except Exception:
        _redis = None
        return None


async def publish_task_event(task_id: str, payload: dict[str, Any]) -> None:
    client = _get_client()
    if client is None:
        return
    event = {"id": str(uuid.uuid4()), "task_id": task_id, "ts": datetime.utcnow().isoformat(), **payload}
    try:
        await client.publish(f"k8s-ops:{task_id}", json.dumps(event))
    except Exception:
        return


@asynccontextmanager
async def task_event_stream(task_id: str) -> AsyncGenerator[AsyncIterator[dict[str, Any]], None]:
    client = _get_client()
    if client is None:
        async def generator() -> AsyncIterator[dict[str, Any]]:
            return
            yield  # type: ignore[unreachable]

        yield generator()
        return

    pubsub = client.pubsub()
    try:
        await pubsub.subscribe(f"k8s-ops:{task_id}")
    except Exception:
        async def generator() -> AsyncIterator[dict[str, Any]]:
            return
            yield  # type: ignore[unreachable]

        yield generator()
        return
    try:
        async def generator() -> AsyncIterator[dict[str, Any]]:
            while True:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message is None:
                    await asyncio.sleep(0.05)
                    continue
                if message["type"] != "message":
                    continue
                data = message["data"]
                if isinstance(data, str):
                    data = json.loads(data)
                yield data
        yield generator()
    finally:
        await pubsub.close()
