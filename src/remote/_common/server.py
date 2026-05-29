from __future__ import annotations

import uvicorn
from a2a.server.apps import A2AFastAPIApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCard
from fastapi import Request
from fastapi.responses import PlainTextResponse

from src.utils import logger
from src.utils.config import get_config
from src.utils.request_context import set_bearer
from src.utils.telemetry import configure_telemetry

log = logger(__name__)


async def build_app(executor, agent_card: AgentCard):
    handler = DefaultRequestHandler(agent_executor=executor, task_store=InMemoryTaskStore())
    app = A2AFastAPIApplication(agent_card=agent_card, http_handler=handler).build()

    @app.middleware("http")
    async def capture_auth(request: Request, call_next):
        auth = request.headers.get("authorization")
        token = auth.split(" ", 1)[1].strip() if auth and auth.lower().startswith("bearer ") else None
        set_bearer(token)
        return await call_next(request)

    async def ok() -> PlainTextResponse:
        return PlainTextResponse("OK")

    for path in ("/healthz", "/readiness", "/liveness"):
        app.add_api_route(path, ok, methods=["GET"], include_in_schema=False)

    return app


async def serve(executor, agent_card: AgentCard, agent_name: str, service_name: str) -> None:
    configure_telemetry(service_name)
    app = await build_app(executor, agent_card)
    cfg = get_config().agent_config_by_name(agent_name)
    server = uvicorn.Server(uvicorn.Config(app=app, host=cfg.host, port=cfg.port, log_level="info"))
    log.info("serving %s on %s:%s", agent_name, cfg.host, cfg.port)
    await server.serve()
