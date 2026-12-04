"""Allowlisted, opt-in, read-only monitoring on Oracle (PhoneBox-inspired)."""

from datetime import datetime, timezone
import os
import re
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Path, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from .phone_pairing import validate_device_token
from .monitoring_status import present

router = APIRouter(prefix='/api/v1/monitoring')
DEVICE = r'^[A-Za-z0-9._-]{1,64}$'
_latest = None


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class Window(Strict):
    window: Literal['primary', 'secondary']
    used_percent: float = Field(ge=0, le=100)
    resets_at: AwareDatetime | None = None
    window_minutes: int | None = Field(default=None, ge=1, le=525600)


class Quota(Strict):
    source: Literal['codex-local-log', 'claude-operator-snapshot']
    observed_at: AwareDatetime
    windows: list[Window] = Field(min_length=1, max_length=2)


class Sessions(Strict):
    running: int = Field(ge=0, le=10000)
    completed: int = Field(ge=0, le=10000)
    interrupted: int = Field(ge=0, le=10000)


class Snapshot(Strict):
    sampled_at: AwareDatetime
    cpu: float | None = Field(default=None, ge=0, le=100)
    ram: float | None = Field(default=None, ge=0, le=100)
    gpu: float | None = Field(default=None, ge=0, le=100)
    vram_used_mb: float | None = Field(default=None, ge=0, le=1000000)
    vram_total_mb: float | None = Field(default=None, gt=0, le=1000000)
    codex: Quota | None = None
    claude: Quota | None = None
    codex_tasks: Sessions | None = None
    claude_processes: int | None = Field(default=None, ge=0, le=10000)


def authorize(device, authorization, write=False):
    if not validate_device_token(device, authorization, allow_bootstrap=False):
        raise HTTPException(401, 'Paired device authentication required.')
    publisher = os.getenv('JARVIS_MONITOR_PUBLISHER', '')
    readers = {value.strip() for value in os.getenv('JARVIS_MONITOR_READERS', '').split(',')}
    if not re.fullmatch(DEVICE, publisher) or device not in ({publisher} if write else readers | {publisher}):
        raise HTTPException(403, 'Monitoring is unavailable for this device.')
    return publisher


@router.put('/{device}')
async def publish(body: Snapshot, response: Response, device: str = Path(pattern=DEVICE),
                  authorization: str | None = Header(default=None)):
    global _latest
    owner = authorize(device, authorization, write=True)
    now = datetime.now(timezone.utc)
    if (not -30 <= (now-body.sampled_at).total_seconds() <= 180
            or body.codex and body.codex.source != 'codex-local-log'
            or body.claude and body.claude.source != 'claude-operator-snapshot'
            or any(quota.observed_at > body.sampled_at for quota in (body.codex,body.claude) if quota)
            or body.vram_used_mb is not None and body.vram_total_mb is not None
            and body.vram_used_mb > body.vram_total_mb):
        raise HTTPException(422, 'Invalid monitoring sample.')
    if _latest and _latest[0] == owner and body.sampled_at <= _latest[1].sampled_at:
        raise HTTPException(409, 'A newer sample is already available.')
    _latest = owner, body
    response.headers['Cache-Control'] = 'no-store'
    return {'received': True}


@router.get('/{device}')
async def read(response: Response, device: str = Path(pattern=DEVICE), authorization: str | None = Header(default=None)):
    owner = authorize(device, authorization)
    response.headers['Cache-Control'] = 'no-store'
    return present(_latest[1].model_dump(mode='json') if _latest and _latest[0] == owner else None)
