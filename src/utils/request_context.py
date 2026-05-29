"""Per-request auth context.

The A2A/HTTP layer captures the inbound Bearer token into a contextvar; the
executor validates it into a Principal and stashes it here. Tool wrappers and the
orchestrator's delegation read the Principal to mint narrowed downstream tokens.
ContextVars propagate down the awaited call chain within one request task.
"""

from __future__ import annotations

from contextvars import ContextVar

from src.utils.auth import Principal

_bearer: ContextVar[str | None] = ContextVar("proptech_bearer", default=None)
_principal: ContextVar[Principal | None] = ContextVar("proptech_principal", default=None)
_thread: ContextVar[str | None] = ContextVar("proptech_thread", default=None)


def set_bearer(token: str | None) -> None:
    _bearer.set(token)


def get_bearer() -> str | None:
    return _bearer.get()


def set_principal(principal: Principal | None) -> None:
    _principal.set(principal)


def get_principal() -> Principal | None:
    return _principal.get()


def set_thread(thread_id: str | None) -> None:
    _thread.set(thread_id)


def get_thread() -> str | None:
    return _thread.get()
