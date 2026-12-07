"""Allowlisted actions for a signed-in Windows desktop."""

import ctypes
import os
from pathlib import Path


MEDIA = {'mute': 0xAD, 'next': 0xB0, 'previous': 0xB1, 'play-pause': 0xB3}


def run(payload):
    if os.name != 'nt' or set(payload) != {'action'}:
        return {'ok': False, 'reason': 'invalid-action'}
    action = payload['action']
    kernel = ctypes.windll.kernel32
    session = ctypes.c_ulong()
    if (not kernel.ProcessIdToSessionId(os.getpid(), ctypes.byref(session))
            or session.value != kernel.WTSGetActiveConsoleSessionId()):
        return {'ok': False, 'reason': 'no-active-console'}
    user = ctypes.windll.user32
    user.OpenInputDesktop.restype = ctypes.c_void_p
    desktop = user.OpenInputDesktop(0, False, 0x0001)
    if not desktop:
        return {'ok': False, 'reason': 'desktop-unavailable'}
    handle = ctypes.c_void_p(desktop)
    try:
        name = ctypes.create_unicode_buffer(64)
        if not user.GetUserObjectInformationW(handle, 2, name, ctypes.sizeof(name), None) or name.value != 'Default':
            return {'ok': False, 'reason': 'desktop-locked'}
    finally:
        user.CloseDesktop(handle)

    system = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32'
    destinations = {'calculator': system / 'calc.exe', 'notepad': system / 'notepad.exe',
                    'youtube': 'https://www.youtube.com/'}
    if root := os.environ.get('ProgramFiles(x86)'):
        destinations['steam'] = Path(root) / 'Steam' / 'steam.exe'
    destinations = {key: value for key, value in destinations.items()
                    if isinstance(value, str) or value.is_file()}
    if action == 'catalog':
        return {'ok': True, 'actions': [*destinations, *MEDIA]}
    if isinstance(action, str) and action in destinations:
        os.startfile(destinations[action])
        return {'ok': True}
    if isinstance(action, str) and action in MEDIA:
        key = MEDIA[action]
        ctypes.windll.user32.keybd_event(key, 0, 0, 0)
        ctypes.windll.user32.keybd_event(key, 0, 2, 0)
        return {'ok': True}
    return {'ok': False, 'reason': 'not-installed-or-unsupported'}
