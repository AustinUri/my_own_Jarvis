"""Private, opt-in commands for the existing interactive Windows worker."""

import os
import re
from typing import Literal, get_args

from fastapi import APIRouter, Header, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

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


class MixerCommand(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Literal['volume', 'mute', 'play', 'pause', 'next', 'previous', 'select-output', 'select-microphone']
    target: str = Field(pattern=r'^[a-f0-9]{24}$')
    value: StrictBool | StrictInt | None = None

    @model_validator(mode='after')
    def check_value(self):
        if self.action == 'volume' and type(self.value) is int and 0 <= self.value <= 100:
            return self
        if self.action == 'mute' and type(self.value) is bool:
            return self
        if self.action not in ('volume', 'mute') and self.value is None:
            return self
        raise ValueError('Invalid mixer value.')


def authorize(device, authorization):
    if not validate_device_token(device, authorization, allow_bootstrap=False):
        raise HTTPException(401, 'Paired device authentication required.')
    grants = {item.strip() for item in os.getenv('JARVIS_COMMAND_DECK_DEVICES', '').split(',') if item.strip()}
    if device not in grants or not os.getenv('JARVIS_ADMIN_DB'):
        raise HTTPException(403, 'Windows control is unavailable for this device.')


async def mixer_request(device, authorization, response, payload):
    authorize(device, authorization)
    response.headers['Cache-Control'] = 'no-store'
    if identity.stopped():
        raise HTTPException(423, 'Lockdown is active.')
    action = payload['action']
    if action != 'list':
        with identity.transaction(write=True) as db:
            if not identity.throttle(db, 'audio-mixer:' + device, 90):
                raise HTTPException(429, 'Wait before sending more audio commands.')
            identity.audit(db, device, 'audio-mixer-requested', action)
    try:
        reply = await device_manager.request(HOST, 'audio_mixer', payload, timeout=22)
    except (ConnectionError, RuntimeError, TimeoutError) as exc:
        raise HTTPException(504, 'Windows did not confirm the mixer request.') from exc
    if action != 'list':
        with identity.transaction(write=True) as db:
            identity.audit(db, device, 'audio-mixer-acknowledged' if reply.get('ok') is True
                           else 'audio-mixer-rejected', action)
    if reply.get('ok') is not True:
        reason = reply.get('reason')
        if reason not in (*HOST_ISSUES, 'audio-target-gone', 'player-not-controllable', 'audio-worker-error',
                          'audio-control-rejected', 'media-provider-unavailable', 'player-ambiguous',
                          'endpoint-kind-mismatch', 'endpoint-readback-failed', 'device-selection-unavailable', 'mixer-busy'):
            reason = 'audio-worker-error'
        raise HTTPException(409, {'reason': reason})
    return {key: reply[key] for key in ('ok', 'rows', 'players', 'playback_available', 'volume', 'muted',
                                           'selected', 'playback') if key in reply}


@router.get('/{device}/mixer')
async def mixer_state(response: Response, device: str = Path(pattern=DEVICE),
                      authorization: str | None = Header(None)):
    return await mixer_request(device, authorization, response, {'action': 'list'})


@router.post('/{device}/mixer')
async def mixer_action(body: MixerCommand, response: Response, device: str = Path(pattern=DEVICE),
                       authorization: str | None = Header(None)):
    return await mixer_request(device, authorization, response, body.model_dump(exclude_none=True))


APP_KEY = re.compile(r'[a-f0-9]{24}')


class AppCommand(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Literal['app-launch', 'app-focus']
    target: str = Field(pattern=r'^[a-f0-9]{24}$')


async def request_apps(device, authorization, response, payload):
    authorize(device, authorization)
    response.headers['Cache-Control'] = 'no-store'
    if identity.stopped():
        raise HTTPException(423, 'Lockdown is active.')
    action = payload['action']
    if action != 'apps-catalog':
        with identity.transaction(write=True) as db:
            if not identity.throttle(db, 'command-deck:' + device, 24):
                raise HTTPException(429, 'Wait before sending more Windows commands.')
            identity.audit(db, device, 'deck-app-requested', action)
    try:
        result = await device_manager.request(HOST, 'command_deck', payload,
                                              timeout=18 if action == 'apps-catalog' else 10)
    except ConnectionError as error:
        raise HTTPException(409, {'reason': 'worker-disconnected'}) from error
    except (TimeoutError, RuntimeError) as error:
        raise HTTPException(504, 'Windows did not confirm the application request.') from error
    if action != 'apps-catalog':
        with identity.transaction(write=True) as db:
            identity.audit(db, device, 'deck-app-acknowledged' if result.get('ok') else 'deck-app-rejected', action)
    if result.get('ok') is not True:
        reason = result.get('reason')
        if reason not in (*HOST_ISSUES, 'app-not-discovered', 'app-window-not-found', 'app-focus-denied',
                          'app-worker-busy', 'app-scan-timeout', 'app-focus-attention'):
            reason = 'apps-worker-error'
        raise HTTPException(409, {'reason': reason})
    return result


@router.get('/{device}/apps')
async def apps_catalog(response: Response, device: str = Path(pattern=DEVICE), authorization: str | None = Header(None)):
    result = await request_apps(device, authorization, response, {'action': 'apps-catalog'})
    items = []
    for entry in result.get('apps', []):
        if not isinstance(entry, dict):
            continue
        ident, name, kind, icon = (entry.get(field) for field in ('id', 'name', 'kind', 'icon'))
        if not isinstance(ident, str) or not APP_KEY.fullmatch(ident) or not isinstance(name, str):
            continue
        if kind not in ('desktop', 'packaged', 'game'):
            continue
        item = {'id': ident, 'name': name[:100], 'kind': kind}
        if isinstance(icon, str) and len(icon) <= 8192 and re.fullmatch(r'[A-Za-z0-9+/]+={0,2}', icon):
            item['icon'] = icon
        items.append(item)
    return {'ok': True, 'apps': items}


@router.post('/{device}/apps')
async def apps_action(body: AppCommand, response: Response, device: str = Path(pattern=DEVICE),
                      authorization: str | None = Header(None)):
    await request_apps(device, authorization, response, body.model_dump())
    return {'ok': True, 'action': body.action, 'target': body.target}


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
