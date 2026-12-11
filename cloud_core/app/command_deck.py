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
Action = Literal['calculator', 'notepad', 'youtube', 'steam', 'play-pause', 'previous', 'next', 'mute',
                 'power-saving-status', 'power-saving-enter', 'power-saving-exit', 'display-off', 'display-on']
ACTIONS = frozenset(get_args(Action))
HOST_ISSUES = frozenset({'no-active-console', 'desktop-unavailable', 'desktop-locked',
                         'not-installed-or-unsupported', 'expired', 'launch-failed',
                         'power-plan-unavailable', 'power-plan-unconfirmed', 'power-plan-changed', 'display-request-failed'})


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
    except ConnectionError:
        return {'status': 'offline', 'reason': 'worker-disconnected', 'actions': []}
    except TimeoutError:
        return {'status': 'offline', 'reason': 'catalog-timeout', 'actions': []}
    except RuntimeError:
        return {'status': 'unavailable', 'reason': 'invalid-worker-response', 'actions': []}
    actions = result.get('actions')
    if result.get('ok') is not True or not isinstance(actions, list):
        reason = result.get('reason')
        if not isinstance(reason, str) or reason not in HOST_ISSUES:
            reason = 'catalog-unsupported'
        return {'status': 'unavailable', 'reason': reason, 'actions': []}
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
    except (ConnectionError, TimeoutError, RuntimeError) as exc:
        with identity.transaction(write=True) as db:
            identity.audit(db, device, 'command-deck-unconfirmed', body.action)
        raise HTTPException(504, 'Windows did not confirm the action. Check the Windows screen before trying again.') from exc
    with identity.transaction(write=True) as db:
        identity.audit(db, device, 'command-deck-delivered' if result.get('ok') is True else 'command-deck-unavailable',
                       body.action)
    if result.get('ok') is not True:
        reason = result.get('reason')
        if not isinstance(reason, str) or reason not in HOST_ISSUES:
            reason = 'action-rejected'
        raise HTTPException(409, {'reason': reason})
    reply = {'ok': True, 'action': body.action, 'state': 'acknowledged'}
    if body.action.startswith('power-saving-') and result.get('power') in (
            'available', 'unavailable', 'managed', 'already-saving', 'unmanaged', 'changed', 'unchanged', 'restored'):
        reply['power'] = result['power']
    return reply
