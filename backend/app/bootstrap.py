"""Minimal stdlib-only ASGI bootstrap launcher for fast port binding (< 2 s on cold containers).

Binds immediately under Uvicorn, answers GET /health (200) and GET /ready (warming/error/delegated)
at once, returns 503 + Retry-After for other routes until app.main:app finishes importing and
running its lifespan startup on the main event loop, and then delegates all HTTP scopes (including
SSE streaming and all FastAPI middleware) directly to the real app.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

logger = logging.getLogger("advisior.bootstrap")

ReceiveFn = Callable[[], Awaitable[dict[str, Any]]]
SendFn = Callable[[dict[str, Any]], Awaitable[None]]
ASGIApp = Callable[[dict[str, Any], ReceiveFn, SendFn], Awaitable[None]]


def _default_app_loader() -> ASGIApp:
    mod = importlib.import_module("app.main")
    return mod.app


async def _send_json(
    send: Callable[[dict[str, Any]], Awaitable[None]],
    status: int,
    payload: dict[str, Any],
    *,
    extra_headers: list[tuple[bytes, bytes]] | None = None,
) -> None:
    body = json.dumps(payload).encode("utf-8")
    headers: list[tuple[bytes, bytes]] = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode("ascii")),
        (b"cache-control", b"no-store"),
    ]
    if extra_headers:
        headers.extend(extra_headers)
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body, "more_body": False})


class BootstrapApp:
    """Zero-heavy-import ASGI shell wrapping lazy import + single-run lifespan of app.main:app."""

    def __init__(self, app_loader: Callable[[], ASGIApp] = _default_app_loader) -> None:
        self._loader = app_loader
        self._real_app: ASGIApp | None = None
        self._state: str = "warming_up"  # warming_up | ready | error
        self._error: str = ""
        self._started_at: float = time.monotonic()
        self._ready_at: float | None = None
        self._startup_task: asyncio.Task[None] | None = None
        self._lifespan_shutdown_event: asyncio.Event | None = None
        self._lifespan_task: asyncio.Task[None] | None = None
        self._lifespan_started: bool = False
        self._lifespan_complete: bool = False

    def _status_payload(self) -> dict[str, Any]:
        elapsed = round(time.monotonic() - self._started_at, 3)
        if self._state == "error":
            return {
                "status": "not_ready",
                "checks": {
                    "bootstrap": {
                        "status": "error",
                        "elapsed_s": elapsed,
                        "detail": self._error,
                    }
                },
            }
        return {
            "status": "not_ready",
            "checks": {
                "bootstrap": {"status": "warming_up", "elapsed_s": elapsed},
                "rules": {"status": "warming_up"},
                "model": {"status": "warming_up"},
                "kb": {"status": "warming_up"},
                "db": {"status": "warming_up"},
                "provider_validation": {"status": "warming_up"},
            },
        }

    async def _run_real_lifespan(self, app: ASGIApp) -> None:
        """Drive the real app's ASGI lifespan exactly once on the main event loop."""
        shutdown_event = self._lifespan_shutdown_event
        assert shutdown_event is not None
        startup_sent = False
        shutdown_sent = False
        startup_done = asyncio.Event()

        async def _recv() -> dict[str, Any]:
            nonlocal startup_sent, shutdown_sent
            if not startup_sent:
                startup_sent = True
                return {"type": "lifespan.startup"}
            await shutdown_event.wait()
            if not shutdown_sent:
                shutdown_sent = True
                return {"type": "lifespan.shutdown"}
            return {"type": "lifespan.shutdown"}

        async def _send(msg: dict[str, Any]) -> None:
            mtype = msg.get("type")
            if mtype == "lifespan.startup.complete":
                startup_done.set()
            elif mtype == "lifespan.startup.failed":
                detail = str(msg.get("message") or "Real app lifespan startup failed.")
                self._state = "error"
                self._error = detail
                logger.error("Bootstrap real app startup failed: %s", detail)
                startup_done.set()
            elif mtype == "lifespan.shutdown.complete":
                pass
            elif mtype == "lifespan.shutdown.failed":
                logger.warning("Bootstrap real app shutdown failed: %s", msg.get("message"))

        scope = {"type": "lifespan", "asgi": {"version": "3.0", "spec_version": "2.0"}}
        self._lifespan_task = asyncio.create_task(app(scope, _recv, _send))
        await startup_done.wait()
        if self._state != "error":
            self._real_app = app
            self._state = "ready"
            self._ready_at = time.monotonic()
            logger.info(
                "Bootstrap ready in %.3fs",
                self._ready_at - self._started_at,
            )

    async def _load_and_start(self) -> None:
        try:
            app = await asyncio.to_thread(self._loader)
        except Exception as exc:  # noqa: BLE001
            self._state = "error"
            self._error = f"Failed to import application: {type(exc).__name__}: {exc}"
            logger.exception("Bootstrap import failed; keeping /health & /ready alive")
            return
        if self._lifespan_started:
            return
        self._lifespan_started = True
        try:
            await self._run_real_lifespan(app)
        except Exception as exc:  # noqa: BLE001
            self._state = "error"
            self._error = f"Failed to start real app lifespan: {type(exc).__name__}: {exc}"
            logger.exception("Bootstrap lifespan startup failed")

    async def __call__(
        self,
        scope: dict[str, Any],
        receive: Callable[[], Awaitable[dict[str, Any]]],
        send: Callable[[dict[str, Any]], Awaitable[None]],
    ) -> None:
        scope_type = scope.get("type")

        if scope_type == "lifespan":
            while True:
                msg = await receive()
                mtype = msg.get("type")
                if mtype == "lifespan.startup":
                    if self._startup_task is None:
                        self._lifespan_shutdown_event = asyncio.Event()
                        self._startup_task = asyncio.create_task(self._load_and_start())
                    await send({"type": "lifespan.startup.complete"})
                elif mtype == "lifespan.shutdown":
                    if not self._lifespan_complete:
                        self._lifespan_complete = True
                        if self._lifespan_shutdown_event is not None:
                            self._lifespan_shutdown_event.set()
                        if self._startup_task is not None and not self._startup_task.done():
                            # Wait briefly for import task; cancel if still stuck
                            try:
                                await asyncio.wait_for(asyncio.shield(self._startup_task), timeout=2.0)
                            except (TimeoutError, asyncio.CancelledError):
                                self._startup_task.cancel()
                        if self._lifespan_task is not None:
                            try:
                                await asyncio.wait_for(self._lifespan_task, timeout=5.0)
                            except (TimeoutError, asyncio.CancelledError):
                                self._lifespan_task.cancel()
                    await send({"type": "lifespan.shutdown.complete"})
                    return
            return

        if scope_type != "http":
            if self._real_app is not None:
                await self._real_app(scope, receive, send)
            return

        # Delegate immediately once real app is ready (preserves SSE streaming & all middleware)
        if self._state == "ready" and self._real_app is not None:
            await self._real_app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path in {"/health", "/v1/health"}:
            await _send_json(send, 200, {"status": "ok", "bootstrap": self._state})
            return

        if path in {"/ready", "/v1/ready"}:
            await _send_json(send, 503, self._status_payload())
            return

        retry_after = b"10" if self._state == "error" else b"3"
        detail = (
            self._error
            if self._state == "error"
            else "Service is warming up. Please retry in a few seconds."
        )
        await _send_json(
            send,
            503,
            {"status": "error" if self._state == "error" else "warming_up", "detail": detail},
            extra_headers=[(b"retry-after", retry_after)],
        )


def create_bootstrap_app(app_loader: Callable[[], ASGIApp] = _default_app_loader) -> BootstrapApp:
    """Create a BootstrapApp instance (injectable loader for unit tests)."""
    return BootstrapApp(app_loader=app_loader)


app = create_bootstrap_app()
