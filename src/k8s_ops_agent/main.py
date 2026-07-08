from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from k8s_ops_agent.api.routes import router as api_router
from k8s_ops_agent.api.sse import sse_router
from k8s_ops_agent.api.websocket import ws_router
from k8s_ops_agent.infrastructure.postgres_client import init_db

app = FastAPI(title="K8s-Ops Agent")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup() -> None:
    await init_db()


app.include_router(api_router)
app.include_router(sse_router)
app.include_router(ws_router)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}
