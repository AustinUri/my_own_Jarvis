"""Private, opt-in commands for the existing interactive Windows worker."""

import os
from typing import Literal, get_args

from fastapi import APIRouter, Header, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict

from . import admin_identity as identity
from .device_bus import device_manager
from .phone_pairing import validate_device_token


router = APIRouter(prefix='/api/v1/command-deck')
HOST = 'uri-windows'
DEVICE = r'^[A-Za-z0-9._-]{1,64}$'
Action = Literal['calculator', 'notepad', 'youtube', 'steam', 'play-pause', 'previous', 'next', 'mute']
ACTIONS = frozenset(get_args(Action))


class Command(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Action


def authorize(device, authorization):
    if not validate_device_token(device, authorization, allow_bootstrap=False):
        raise HTTPException(401, 'Paired device authentication required.')
    grants = {item.strip() for item in os.getenv('JARVIS_COMMAND_DECK_DEVICES', '').split(',') if item.strip()}
    if device not in grants or not os.getenv('JARVIS_ADMIN_DB'):
        raise HTTPException(403, 'Windows control is unavailable for this device.')


@router.get('/{device}')
async def catalog(response: Response, device: str = Path(pattern=DEVICE), authorization: str | None = Header(None)):
    authorize(device, authorization)
    response.headers['Cache-Control'] = 'no-store'
    if identity.stopped():
        return {'status': 'locked', 'actions': []}
    try:
        result = await device_manager.request(HOST, 'command_deck', {'action': 'catalog'}, timeout=4)
    except (ConnectionError, TimeoutError, RuntimeError):
        return {'status': 'offline', 'actions': []}
    actions = result.get('actions')
    if not isinstance(actions, list):
        return {'status': 'unavailable', 'actions': []}
    return {'status': 'ready', 'actions': [value for value in actions if isinstance(value, str) and value in ACTIONS]}


@router.post('/{device}')
async def submit(body: Command, response: Response, device: str = Path(pattern=DEVICE),
                 authorization: str | None = Header(None)):
    authorize(device, authorization)
    response.headers['Cache-Control'] = 'no-store'
    if identity.stopped():
        raise HTTPException(423, 'Lockdown is active.')
    with identity.transaction(write=True) as db:
        if not identity.throttle(db, 'command-deck:' + device, 24):
            raise HTTPException(429, 'Wait before sending more Windows commands.')
        identity.audit(db, device, 'command-deck-requested', body.action)
    try:
        result = await device_manager.request(HOST, 'command_deck', {'action': body.action}, timeout=5)
    except TimeoutError as exc:
        raise HTTPException(504, 'Windows did not confirm the action. Check the Windows screen before trying again.') from exc
    except (ConnectionError, RuntimeError) as exc:
        raise HTTPException(409, 'Windows is unavailable. Check the host and retry.') from exc
    with identity.transaction(write=True) as db:
        identity.audit(db, device, 'command-deck-delivered' if result.get('ok') is True else 'command-deck-unavailable',
                       body.action)
    if result.get('ok') is not True:
        raise HTTPException(409, 'The Windows action is unavailable.')
    return {'ok': True, 'action': body.action}
