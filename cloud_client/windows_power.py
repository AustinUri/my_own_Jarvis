"""Reversible Power Saver selection for the authenticated Command Deck worker."""

import os
from pathlib import Path
import re
import subprocess

from core.windows_startup import state_directory


SAVER = 'a1841308-3541-4fab-bc81-f71556f20b4a'
GUID = re.compile(r'\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b')
ACTIONS = ('power-saving-status', 'power-saving-enter', 'power-saving-exit')


def _powercfg(*args):
    executable = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32/powercfg.exe'
    return subprocess.run([executable, *args], capture_output=True, text=True, errors='replace',
                          timeout=1.5, check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout.lower()


def _active_scheme():
    match = GUID.search(_powercfg('/getactivescheme'))
    if not match:
        raise ValueError('Active scheme missing')
    return match[0]


def run(action):
    try:
        return _transition(action, state_directory() / 'deck-power-scheme.txt')
    except (OSError, ValueError, subprocess.SubprocessError):
        return {'ok': False, 'reason': 'power-plan-unconfirmed'}


def _transition(action, receipt):
    current = _active_scheme()
    previous = receipt.read_text(encoding='ascii').strip() if receipt.exists() else ''
    if previous and not GUID.fullmatch(previous):
        return {'ok': False, 'reason': 'power-plan-unconfirmed'}
    if action == 'power-saving-status':
        if previous and current not in (SAVER, previous):
            return {'ok': True, 'power': 'changed'}
        supported = SAVER in GUID.findall(_powercfg('/list'))
        return {'ok': True, 'power': 'managed' if current == SAVER and previous else
                'already-saving' if current == SAVER else 'available' if supported else 'unavailable'}
    if action == 'power-saving-enter':
        if current == SAVER:
            return {'ok': True, 'power': 'managed' if previous else 'already-saving'}
        if SAVER not in GUID.findall(_powercfg('/list')):
            return {'ok': False, 'reason': 'power-plan-unavailable'}
        if previous and previous != current:
            return {'ok': False, 'reason': 'power-plan-changed'}
        # Save recovery state before requesting a Windows mutation.
        pending = receipt.with_suffix('.tmp')
        pending.write_text(current, encoding='ascii')
        pending.replace(receipt)
        _powercfg('/setactive', SAVER)
        if _active_scheme() == SAVER:
            return {'ok': True, 'power': 'managed'}
        return {'ok': False, 'reason': 'power-plan-unconfirmed'}
    if action != 'power-saving-exit':
        return {'ok': False, 'reason': 'invalid-action'}
    if not previous:
        return {'ok': True, 'power': 'unmanaged'}
    if current != SAVER:
        receipt.unlink()
        return {'ok': True, 'power': 'unchanged'}
    _powercfg('/setactive', previous)
    if _active_scheme() != previous:
        return {'ok': False, 'reason': 'power-plan-unconfirmed'}
    receipt.unlink()
    return {'ok': True, 'power': 'restored'}
