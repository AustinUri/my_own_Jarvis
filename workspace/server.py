from __future__ import annotations

import asyncio
import json
import os
import threading
from uuid import uuid4
from dataclasses import asdict
from pathlib import Path
from sqlite3 import Error as SQLiteError
from typing import Any, Callable

import psutil

from core.resource_governor import ResourceGovernor
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect


class WorkspaceConnectionManager:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._lock = threading.Lock()

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        with self._lock:
            self._clients.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        with self._lock:
            self._clients.discard(websocket)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        message = json.dumps(payload, ensure_ascii=False, default=str)
        with self._lock:
            clients = list(self._clients)
        dead: list[WebSocket] = []
        for client in clients:
            try:
                await client.send_text(message)
            except Exception:
                dead.append(client)
        if dead:
            with self._lock:
                for client in dead:
                    self._clients.discard(client)

    def publish_from_thread(self, payload: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        asyncio.run_coroutine_threadsafe(self.broadcast(payload), loop)


class WorkspaceServer:
    def __init__(
        self,
        base_dir: Path,
        config,
        command_handler: Callable[[dict[str, Any]], None],
        snapshot_provider: Callable[[], dict[str, Any]],
        profile_store=None,
        on_client_connected: Callable[[], None] | None = None,
        port: int = 8765,
        on_open_workspace: Callable[[], None] | None = None,
    ) -> None:
        self.base_dir = base_dir
        self.config = config
        self.command_handler = command_handler
        self.snapshot_provider = snapshot_provider
        self.profile_store = profile_store
        self.on_client_connected = on_client_connected
        self.on_open_workspace = on_open_workspace
        self.authority = f"127.0.0.1:{port}"
        self.origin = f"http://{self.authority}"
        self.manager = WorkspaceConnectionManager()
        self.resource_governor = ResourceGovernor(config)
        self.app = FastAPI(title="JARVIS Workspace API", version="29.2")
        self._configure_routes()

    def _configure_routes(self) -> None:
        app = self.app
        manager = self.manager
        dist = self.base_dir / "workspace_ui" / "dist"
        assets = dist / "assets"
        from core.capabilities import website_intake
        from core.capabilities.business_center import _website

        inquiry_limit = website_intake.RateLimit()

        def inquiry_error(message: str, status: int, headers=None):
            return JSONResponse({"error": message}, status_code=status,
                                headers={"Cache-Control": "no-store", **(headers or {})})

        @app.middleware("http")
        async def require_local_dashboard(request: Request, call_next):
            if request.headers.getlist("host") != [self.authority]:
                return JSONResponse({"error": "Invalid dashboard host"}, status_code=403)
            if request.method not in {"GET", "HEAD"} and request.headers.getlist("origin") != [self.origin]:
                return JSONResponse({"error": "Invalid dashboard origin"}, status_code=403)
            return await call_next(request)

        @app.on_event("startup")
        async def _startup() -> None:
            manager.bind_loop(asyncio.get_running_loop())
            asyncio.create_task(self._metrics_loop())

        @app.get("/api/health")
        async def health() -> dict[str, Any]:
            return {"ok": True, "version": 29, "build": "29.2", "service": "jarvis-workspace", "pid": os.getpid()}

        if self.on_open_workspace is not None:
            @app.post("/api/open-workspace")
            async def open_workspace(request: Request) -> Response:
                if not request.client or request.client.host != "127.0.0.1":
                    return Response(status_code=403)
                self.on_open_workspace()
                return Response(status_code=204)

        @app.get("/api/profiles")
        async def profiles() -> JSONResponse:
            return JSONResponse(self.profile_store.list() if self.profile_store is not None else {})

        @app.post("/api/profiles/{name}")
        async def save_profile(name: str, payload: dict[str, Any]) -> JSONResponse:
            if self.profile_store is None:
                return JSONResponse({"ok": False, "error": "Profile store unavailable"}, status_code=503)
            saved = self.profile_store.save(name, payload)
            return JSONResponse({"ok": True, "profile": saved})

        @app.delete("/api/profiles/{name}")
        async def delete_profile(name: str) -> JSONResponse:
            if self.profile_store is None:
                return JSONResponse({"ok": False}, status_code=503)
            return JSONResponse({"ok": self.profile_store.delete(name)})

        @app.get("/api/snapshot")
        async def snapshot() -> JSONResponse:
            return JSONResponse(self.snapshot_provider())

        @app.get("/api/monitoring/local")
        async def local_monitoring(request: Request) -> JSONResponse:
            from cloud_client.monitoring import snapshot as collect_monitoring
            from cloud_core.app.monitoring_status import present
            from psutil import Error as ProcessError

            if (not request.client or request.client.host != "127.0.0.1"
                    or request.headers.get("sec-fetch-site") == "cross-site"):
                return inquiry_error("Local dashboard access required.", 403)
            try:
                sample = await run_in_threadpool(collect_monitoring)
            except (OSError, ProcessError):
                sample = None
            return JSONResponse(present(sample), headers={"Cache-Control": "no-store"})

        @app.get("/api/widgets")
        async def widgets() -> JSONResponse:
            manifest = self.base_dir / "workspace_ui" / "widget_manifest.json"
            try:
                return JSONResponse(json.loads(manifest.read_text(encoding="utf-8")))
            except Exception:
                return JSONResponse([])

        @app.api_route("/api/management", methods=["GET", "POST"])
        async def management(request: Request):
            from workspace.management_client import request as oracle_management
            if not request.client or request.client.host != "127.0.0.1" or request.headers.get("sec-fetch-site") == "cross-site":
                return inquiry_error("Local dashboard access required.", 403)
            action = None
            if request.method == "POST":
                length = request.headers.get("content-length", "")
                if len(length) > 5 or not length.isascii() or not length.isdecimal() or int(length) > 66000:
                    return inquiry_error("Invalid management request.", 400)
                try:
                    action = await request.json()
                    if not isinstance(action, dict):
                        raise ValueError()
                except ValueError:
                    return inquiry_error("Invalid management request.", 400)
            code, data = await run_in_threadpool(oracle_management, action)
            if isinstance(data, bytes):
                return Response(data, status_code=code, media_type="application/zip",
                                headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                                         "Content-Disposition": 'attachment; filename="listing-package.zip"'})
            return JSONResponse(data, status_code=code, headers={"Cache-Control": "no-store"})

        @app.get("/skill-artifacts/{ident}/{kind}/{member:path}")
        async def skill_artifact(ident: str, kind: str, member: str, request: Request):
            from core.capabilities.orchestration import artifact
            if request.headers.get("sec-fetch-site") == "cross-site" or kind == 'folder':
                return JSONResponse({"error": "Artifact access denied"}, status_code=403)
            try:
                path = artifact(self.base_dir, ident, kind, member)
            except (ValueError, OSError):
                return JSONResponse({"error": "Artifact unavailable"}, status_code=404)
            headers = {
                "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; media-src 'self'; form-action 'none'; frame-ancestors 'none'",
            }
            if kind == "site" and path.name == "index.html" and request.client and request.client.host == "127.0.0.1":
                try:
                    settings = website_intake.load(self.base_dir.resolve(), ident)
                    if settings:
                        _website(self.base_dir.resolve(), ident)
                        page = website_intake.preview(path, ident, settings)
                        if page is not None:
                            headers["Content-Security-Policy"] = headers["Content-Security-Policy"].replace(
                                "form-action 'none'", "form-action 'self'")
                            return HTMLResponse(page, headers=headers)
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    return inquiry_error("The local intake configuration is invalid.", 503)
            return FileResponse(path, filename=path.name if kind in ('zip', 'source') else None, headers=headers)

        @app.get("/website-inquiry/{ident}")
        async def website_inquiry_read(ident: str):
            return inquiry_error("Submit the website contact form.", 405, {"Allow": "POST"})

        @app.post("/website-inquiry/{ident}")
        async def website_inquiry(ident: str, request: Request):
            if not request.client or request.client.host != "127.0.0.1":
                return inquiry_error("Local preview access required.", 403)
            root = self.base_dir.resolve()
            try:
                settings = website_intake.load(root, ident)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                return inquiry_error("The local intake configuration is invalid.", 503)
            if not settings:
                return inquiry_error("This website has no local intake configured.", 404)
            try:
                trace = _website(root, ident)
            except (OSError, ValueError, KeyError, TypeError):
                return inquiry_error("This preview is unavailable.", 404)
            if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/x-www-form-urlencoded":
                return inquiry_error("Submit the website contact form.", 415)
            if not inquiry_limit.allow(ident):
                return inquiry_error("Too many submissions. Wait a minute and retry.", 429, {"Retry-After": "60"})
            body = bytearray()
            try:
                async with asyncio.timeout(5):
                    async for chunk in request.stream():
                        if len(body) + len(chunk) > website_intake.MAX_BODY:
                            return inquiry_error("The inquiry is too large.", 413)
                        body.extend(chunk)
            except (TimeoutError, ClientDisconnect):
                return inquiry_error("The inquiry timed out.", 408)
            try:
                form = website_intake.parse(body, settings[2])
                website_intake.require_synthetic_address(root, trace, form["email"])
            except ValueError as error:
                return inquiry_error(str(error), 400)
            try:
                reused = await run_in_threadpool(website_intake.submit, root, ident, settings, form)
            except (OSError, RuntimeError, ValueError, KeyError, TypeError, SQLiteError):
                return inquiry_error("The CRM could not confirm receipt. Please try again later.", 503)
            lang = form["language"]
            message, link = ("הפנייה התקבלה.", "חזרה לאתר") if lang == "he" else ("Your inquiry was received.", "Back to the website")
            direction = "rtl" if lang == "he" else "ltr"
            return HTMLResponse(
                f'<!doctype html><html lang="{lang}" dir="{direction}"><meta charset="utf-8">'
                f'<title>{message}</title><main><h1>{message}</h1>'
                f'<a href="/skill-artifacts/{ident}/site/index.html">{link}</a></main></html>',
                status_code=200 if reused else 201, headers={"Cache-Control": "no-store",
                                          "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'"})

        @app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket) -> None:
            if (websocket.headers.getlist("host") != [self.authority]
                    or websocket.headers.getlist("origin") != [self.origin]):
                await websocket.close(code=1008)
                return
            await manager.connect(websocket)
            talk_source = f'workspace:{uuid4()}'
            talk_requested = False
            try:
                await websocket.send_text(json.dumps({"type": "snapshot", "payload": self.snapshot_provider()}, ensure_ascii=False, default=str))
                if self.on_client_connected is not None:
                    try:
                        self.on_client_connected()
                    except Exception:
                        pass
                while True:
                    raw = await websocket.receive_text()
                    try:
                        payload = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(payload, dict):
                        if payload.get('action') == 'voice_button':
                            body = payload.get('payload')
                            phase = body.get('phase') if isinstance(body, dict) else None
                            talk_requested |= phase == 'press'
                            payload = {'action': 'voice_button', 'source': talk_source, 'phase': phase}
                        self.command_handler(payload)
            except WebSocketDisconnect:
                pass
            finally:
                if talk_requested:
                    self.command_handler({'action': 'voice_button', 'source': talk_source, 'phase': 'cancel'})
                await manager.disconnect(websocket)

        if assets.exists():
            app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

        @app.get("/")
        async def index() -> FileResponse:
            index_file = dist / "index.html"
            if not index_file.exists():
                raise RuntimeError("The tracked workspace_ui/dist bundle is incomplete. Check the repository checkout.")
            return FileResponse(index_file, headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache"})

        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str):
            candidate = (dist / full_path).resolve()
            if candidate.is_relative_to(dist.resolve()) and candidate.is_file():
                return FileResponse(candidate, headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache"})
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache"})

    async def _metrics_loop(self) -> None:
        while True:
            try:
                battery = psutil.sensors_battery()
                metrics = self.resource_governor.snapshot().to_dict()
                metrics["battery"] = None if battery is None else round(float(battery.percent), 1)
                payload = {
                    "type": "system_metrics",
                    "payload": metrics,
                }
                await self.manager.broadcast(payload)
            except Exception:
                pass
            await asyncio.sleep(2.0)

    def publish(self, event_type: str, payload: Any) -> None:
        self.manager.publish_from_thread({"type": event_type, "payload": payload})
