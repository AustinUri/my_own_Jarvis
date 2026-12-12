from __future__ import annotations

import asyncio
import base64
from contextlib import suppress
from datetime import datetime, timezone
from io import BytesIO
import json
import logging
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import websockets
from websockets.exceptions import WebSocketException

# Support both module execution and the existing direct-script launcher.
if not __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.gaming_mode import require_local_ai_available
from core.windows_startup import startup_log


DEVICE_ID = "uri-windows"
DEVICE_TYPE = "windows"

CLOUD_URL = (
    f"wss://uri-jarvis.duckdns.org/api/v1/ws/"
    f"{DEVICE_ID}?device_type={DEVICE_TYPE}"
)

TOKEN_FILE = (
    Path(os.environ.get("LOCALAPPDATA", Path.home()))
    / "Jarvis"
    / "cloud.token"
)

LM_STUDIO_URL = os.getenv(
    "JARVIS_WINDOWS_LM_STUDIO_URL",
    "http://127.0.0.1:1234",
).rstrip("/")

AI_MODEL = os.getenv(
    "JARVIS_WINDOWS_AI_MODEL",
    "jarvis-qwen",
)

AI_TIMEOUT = float(
    os.getenv(
        "JARVIS_WINDOWS_AI_TIMEOUT",
        "180",
    )
)


def load_token() -> str:
    paired = TOKEN_FILE.with_name('cloud-worker.token')
    path = paired if paired.is_file() else TOKEN_FILE
    if not path.is_file():
        raise RuntimeError(
            f"Cloud token not found: {TOKEN_FILE}"
        )

    token = path.read_text(
        encoding="utf-8",
    ).strip()

    if not token:
        raise RuntimeError(
            "Cloud token file is empty"
        )

    return token


def run_local_reasoning(payload: dict) -> dict:
    require_local_ai_available()
    text = str(payload.get("text") or "").strip()

    if not text:
        raise RuntimeError(
            "Reasoning job contains no text"
        )

    system = str(
        payload.get("system")
        or "You are JARVIS. Give a clear, accurate, practical answer."
    ).strip()

    temperature = float(
        payload.get("temperature", 0.2)
    )

    requested_max_tokens = int(
        payload.get("max_tokens", 700)
    )

    deep = bool(
        payload.get("deep", False)
    )

    # Qwen reasoning and final-answer tokens share the same output budget.
    # Deep work therefore gets enough room to reason AND finish its answer.
    max_tokens = (
        max(requested_max_tokens, 1200)
        if deep
        else requested_max_tokens
    )

    combined_input = (
        f"System instructions:\n{system}\n\n"
        f"User request:\n{text}"
    )

    body = {
        "model": AI_MODEL,
        "input": combined_input,
        "reasoning": "on" if deep else "off",
        "temperature": temperature,
        "max_output_tokens": max_tokens,
        "store": False,
    }

    request = Request(
        f"{LM_STUDIO_URL}/api/v1/chat",
        data=json.dumps(
            body,
            ensure_ascii=False,
        ).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    require_local_ai_available()
    try:
        with urlopen(
            request,
            timeout=AI_TIMEOUT,
        ) as response:
            raw = json.loads(
                response.read().decode("utf-8")
            )

    except HTTPError as exc:
        try:
            detail = exc.read().decode(
                "utf-8",
                errors="replace",
            )[:1000]
        except Exception:
            detail = ""

        raise RuntimeError(
            f"LM Studio returned HTTP {exc.code}: {detail}"
        ) from exc

    except (
        URLError,
        TimeoutError,
        OSError,
        json.JSONDecodeError,
    ) as exc:
        raise RuntimeError(
            f"LM Studio request failed: {exc}"
        ) from exc

    output = raw.get("output")

    if not isinstance(output, list):
        raise RuntimeError(
            "LM Studio returned no output list"
        )

    parts = []

    for item in output:
        if not isinstance(item, dict):
            continue

        if item.get("type") != "message":
            continue

        content = item.get("content")

        if isinstance(content, str) and content.strip():
            parts.append(content.strip())

    answer = "\n".join(parts).strip()

    if not answer:
        stats = raw.get("stats")

        if not isinstance(stats, dict):
            stats = {}

        reasoning_tokens = int(
            stats.get("reasoning_output_tokens") or 0
        )
        total_tokens = int(
            stats.get("total_output_tokens") or 0
        )

        # Never send the model's private reasoning trace back to Cloud Core.
        raise RuntimeError(
            "Windows Qwen produced no final answer "
            f"(reasoning_tokens={reasoning_tokens}, "
            f"total_output_tokens={total_tokens}, "
            f"budget={max_tokens})"
        )

    stats = raw.get("stats")

    if not isinstance(stats, dict):
        stats = {}

    return {
        "ok": True,
        "provider": "windows-qwen",
        "model": raw.get(
            "model_instance_id",
            AI_MODEL,
        ),
        "text": answer,
        "reasoning": "on" if deep else "off",
        "stats": stats,
    }


async def process_job(
    websocket,
    job: dict,
):
    job_id = str(
        job.get("job_id") or ""
    )

    job_type = str(
        job.get("job_type") or ""
    )

    payload = job.get("payload")

    if not isinstance(payload, dict):
        payload = {}

    result = {
        "type": "job_result",
        "job_id": job_id,
        "ok": False,
    }

    try:
        if job_type == "claude_code":
            from services.claude_orchestrator import run_skill as run_claude_skill
            claude_result = await asyncio.to_thread(run_claude_skill, payload)
            claude_result["type"] = "job_result"
            claude_result["job_id"] = job_id
            return claude_result

        if job_type == "management_website_qa":
            from core.capabilities.orchestration import run
            ident = str(payload.get("website_run") or "")
            if not re.fullmatch(r"\d{8}-\d{6}-[a-f0-9]{8}", ident):
                raise ValueError("An approved Website Factory run is required.")
            trace = await asyncio.to_thread(run, Path(__file__).resolve().parents[1], 'launch-proof',
                                            f'Verify launch readiness for website run {ident}')
            result.update(ok=trace.get('status') == 'passed', receipt=trace.get('id'))
            if result['ok'] and re.fullmatch(r"\d{8}-\d{6}-[a-f0-9]{8}", str(result['receipt'])):
                from PIL import Image
                folder = Path(__file__).resolve().parents[1] / 'var/skill-runs' / result['receipt']
                screenshot = folder / 'website-qa/mobile.png'
                proof = folder / 'launch-proof.json'
                if screenshot.is_file() and proof.is_file():
                    with Image.open(screenshot) as image:
                        image.thumbnail((256, 384))
                        output = BytesIO()
                        image.convert('P', palette=Image.Palette.ADAPTIVE, colors=96).save(output, format='PNG', optimize=True)
                    if len(output.getvalue()) <= 48_000:
                        result['preview'] = base64.b64encode(output.getvalue()).decode('ascii')
                        data = json.loads(proof.read_text(encoding='utf-8'))
                        result['report'] = {key: data.get(key) for key in ('source_run', 'status')}
        elif job_type == "audio_mixer":
            sent_at = datetime.fromisoformat(job.get("created_at", ""))
            age = (datetime.now(timezone.utc) - sent_at).total_seconds()
            # Allow clock skew between the authenticated Oracle bus and Windows.
            if -3 <= age < 18:
                remaining = 18 - max(age, 0)
                executable = Path(sys.executable).with_name("python.exe")
                process = await asyncio.to_thread(
                    subprocess.run, [executable, "-m", "cloud_client.windows_mixer"],
                    input=json.dumps({"payload": payload, "deadline": time.monotonic() + remaining}),
                    capture_output=True, text=True, timeout=remaining,
                    creationflags=subprocess.CREATE_NO_WINDOW, check=True,
                )
                result.update(json.loads(process.stdout))
            else:
                result["reason"] = "expired"
        elif job_type == "command_deck":
            from cloud_client.windows_deck import run
            sent_at = datetime.fromisoformat(job.get("created_at", ""))
            age = (datetime.now(timezone.utc) - sent_at).total_seconds()
            action = payload.get("action")
            if action in ("apps-catalog", "app-launch", "app-focus"):
                remaining = (15 if action == "apps-catalog" else 8) - max(age, 0)
                if age < -3 or remaining <= 0:
                    startup_log("worker").warning("App Library request expired at dispatch (age %.1fs).", age)
                    result["reason"] = "expired"
                else:
                    executable = Path(sys.executable).with_name("python.exe")
                    try:
                        process = await asyncio.to_thread(
                            subprocess.run, [executable, "-m", "cloud_client.windows_apps"],
                            input=json.dumps({"payload": payload, "deadline": time.monotonic() + remaining}),
                            capture_output=True, text=True, timeout=remaining,
                            creationflags=subprocess.CREATE_NO_WINDOW, check=True,
                        )
                        result.update(json.loads(process.stdout))
                    except subprocess.TimeoutExpired:
                        result["reason"] = "app-scan-timeout"
            elif action == "catalog" or -1 <= age < 4:
                result.update(await asyncio.to_thread(run, payload))
            else:
                result["reason"] = "expired"
            if not result.get("ok"):
                startup_log("worker").warning("Deck request unavailable (%s).",
                                               result.get("reason", "expired"))
        elif job_type == "controlled_learning":
            from core.capabilities.learning_worker import run as run_learning
            root = Path(__file__).resolve().parents[1]
            result.update(await asyncio.to_thread(run_learning, payload, root))
        elif job_type == "reasoning":
            worker_result = await asyncio.to_thread(
                run_local_reasoning,
                payload,
            )

            result.update(worker_result)

        else:
            result["error"] = (
                f"Unsupported Windows job type: {job_type}"
            )

    except Exception as exc:
        if job_type == "audio_mixer":
            diagnostics = getattr(exc, "stderr", b"") or b""
            if isinstance(diagnostics, bytes):
                diagnostics = diagnostics.decode(errors="replace")
            stages = re.findall(r"mixer-stage:(playback|core-audio|result)", diagnostics)
            startup_log("worker").warning("Audio mixer failed (%s, stage %s).", type(exc).__name__,
                                           stages[-1] if stages else "startup")
            result["reason"] = "audio-worker-error"
        elif job_type == "command_deck":
            startup_log("worker").warning("Deck command failed (%s).", type(exc).__name__)
            result["error"] = "Windows action unavailable."
            if isinstance(exc, OSError):
                result["reason"] = "launch-failed"
        elif job_type == "controlled_learning":
            result["error"] = "local-learning-unavailable"
        else:
            result["error"] = "Local website check failed." if job_type == "management_website_qa" else str(exc)

    await websocket.send(
        json.dumps(
            result,
            ensure_ascii=False,
        )
    )


async def heartbeat(websocket):
    while True:
        await asyncio.sleep(30)
        await websocket.send("ping")


async def run_serial_jobs(websocket, jobs):
    while True:
        await process_job(websocket, await jobs.get())


async def monitoring_loop():
    from cloud_client.monitoring import publish

    while True:
        await asyncio.to_thread(publish)
        await asyncio.sleep(60)


_WINDOWS_DEVICE_INSTANCE_LOCK = None


def acquire_single_instance() -> bool:
    """Allow only one uri-windows Device Bus worker per Windows login.

    Two workers using the same device_id continually replace each other on
    Oracle, producing repeated WebSocket close code 1000/reconnect loops.
    """
    global _WINDOWS_DEVICE_INSTANCE_LOCK

    if os.name != "nt":
        return True

    import msvcrt

    lock_path = (
        Path(os.environ.get("LOCALAPPDATA", Path.home()))
        / "Jarvis"
        / "windows_device.lock"
    )
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    handle = open(lock_path, "a+b")
    handle.seek(0, os.SEEK_END)
    if handle.tell() < 1:
        handle.write(b"0")
        handle.flush()
    handle.seek(0)

    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        handle.close()
        return False

    _WINDOWS_DEVICE_INSTANCE_LOCK = handle
    return True


async def run(*, url=CLOUD_URL, retry_seconds=5, log=None):
    log = log or logging.getLogger(__name__)
    delay = retry_seconds
    while True:
        try:
            token = load_token()
            async with websockets.connect(
                url,
                additional_headers={
                    "Authorization": f"Bearer {token}"
                },
                ping_interval=20,
                ping_timeout=20,
                open_timeout=10,
                close_timeout=5,
            ) as websocket:
                welcome = json.loads(await asyncio.wait_for(websocket.recv(), timeout=10))
                if not isinstance(welcome, dict) or welcome.get("type") != "welcome" or welcome.get("device_id") != DEVICE_ID:
                    raise ValueError("Unexpected Device Bus handshake.")
                log.info("Oracle Device Bus handshake passed.")
                delay = retry_seconds
                jobs = asyncio.Queue(maxsize=16)
                tasks = [asyncio.create_task(heartbeat(websocket)), asyncio.create_task(run_serial_jobs(websocket, jobs))]
                tasks.append(asyncio.create_task(monitoring_loop()))
                learning_job = None
                mixer_job = None
                apps_job = None
                try:
                    async for raw in websocket:
                        try:
                            message = json.loads(raw)
                        except (ValueError, TypeError):
                            continue
                        if isinstance(message, dict) and message.get("type") == "job":
                            inputs = message.get("payload")
                            if (message.get("job_type") == "command_deck" and isinstance(inputs, dict)
                                    and inputs.get("action") in ("apps-catalog", "app-launch", "app-focus")):
                                if apps_job and not apps_job.done():
                                    await websocket.send(json.dumps({"type": "job_result", "ok": False,
                                        "job_id": message.get("job_id"), "reason": "app-worker-busy"}))
                                else:
                                    apps_job = asyncio.create_task(process_job(websocket, message))
                                continue
                            if message.get("job_type") == "audio_mixer":
                                if mixer_job and not mixer_job.done():
                                    await websocket.send(json.dumps({"type": "job_result", "ok": False,
                                        "job_id": message.get("job_id"), "reason": "mixer-busy"}))
                                else:
                                    mixer_job = asyncio.create_task(process_job(websocket, message))
                                continue
                            if message.get("job_type") == "controlled_learning":
                                if learning_job and not learning_job.done():
                                    await websocket.send(json.dumps({"type": "job_result", "ok": False,
                                        "job_id": message.get("job_id"), "error": "learning-worker-busy"}))
                                else:
                                    learning_job = asyncio.create_task(process_job(websocket, message))
                                continue
                            try:
                                jobs.put_nowait(message)
                            except asyncio.QueueFull:
                                await websocket.send(json.dumps({"type": "job_result", "ok": False,
                                    "job_id": message.get("job_id"), "reason": "worker-busy"}))
                    log.warning("Oracle closed the connection. Reconnecting in %s seconds.", delay)
                finally:
                    if apps_job:
                        apps_job.cancel()
                        with suppress(asyncio.CancelledError, WebSocketException):
                            await apps_job
                    if mixer_job:
                        mixer_job.cancel()
                        with suppress(asyncio.CancelledError, WebSocketException):
                            await mixer_job
                    if learning_job:
                        learning_job.cancel()
                        with suppress(asyncio.CancelledError, WebSocketException):
                            await learning_job
                    for task in tasks:
                        task.cancel()
                    for task in tasks:
                        with suppress(asyncio.CancelledError, WebSocketException):
                            await task
        except (OSError, ValueError, RuntimeError, WebSocketException) as exc:
            log.warning("Oracle unavailable (%s). Retrying in %s seconds.", type(exc).__name__, delay)
        await asyncio.sleep(delay)
        delay = min(delay*2, 60)


if __name__ == "__main__":
    log = startup_log("worker")
    if not acquire_single_instance():
        log.info("Duplicate Device Bus worker suppressed.")
        raise SystemExit(0)
    log.info("Device Bus worker starting (pid %s).", os.getpid())
    try:
        asyncio.run(run(log=log))
    except KeyboardInterrupt:
        log.info("Device Bus worker stopped.")
    except Exception as exc:
        log.error("Device Bus worker failed: %s", type(exc).__name__)
        raise
