"""Allowlisted actions for a signed-in Windows desktop."""

import ctypes
import os
from pathlib import Path
import subprocess


MEDIA = {'mute': 0xAD, 'next': 0xB0, 'previous': 0xB1, 'play-pause': 0xB3}
DISPLAY_POWER = {'display-off': 2, 'display-on': -1}
YOUTUBE = 'https://www.youtube.com/'


def installed_executable(candidates, names):
    for value in candidates:
        path = Path(value)
        if not path.is_absolute() or path.drive.startswith('\\\\'):
            continue
        try:
            path = path.resolve(strict=True)
        except OSError:
            continue
        if not path.drive.startswith('\\\\') and path.name.lower() in names and path.is_file():
            return path
    return None


def app_paths(application):
    import winreg

    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            path = r'Software\Microsoft\Windows\CurrentVersion\App Paths' + '\\' + application
            with winreg.OpenKey(hive, path) as key:
                value, _ = winreg.QueryValueEx(key, '')
                if isinstance(value, str):
                    yield os.path.expandvars(value.strip('"'))
        except OSError:
            continue


def steam_paths():
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as key:
            value, _ = winreg.QueryValueEx(key, 'SteamExe')
            if isinstance(value, str):
                yield os.path.expandvars(value.strip('"'))
    except OSError:
        pass
    yield from app_paths('steam.exe')
    if root := os.environ.get('ProgramFiles(x86)'):
        yield Path(root) / 'Steam' / 'steam.exe'


def opera_gx_paths():
    if local := os.environ.get('LOCALAPPDATA'):
        folder = Path(local) / 'Programs' / 'Opera GX'
        yield folder / 'opera.exe'
        yield folder / 'launcher.exe'


def console_session_issue():
    if os.name != 'nt':
        return 'no-active-console'
    kernel = ctypes.windll.kernel32
    session = ctypes.c_ulong()
    if (not kernel.ProcessIdToSessionId(os.getpid(), ctypes.byref(session))
            or session.value != kernel.WTSGetActiveConsoleSessionId()):
        return 'no-active-console'


def desktop_issue():
    if issue := console_session_issue():
        return issue
    user = ctypes.windll.user32
    user.OpenInputDesktop.restype = ctypes.c_void_p
    desktop = user.OpenInputDesktop(0, False, 0x0001)
    if not desktop:
        return 'desktop-unavailable'
    handle = ctypes.c_void_p(desktop)
    try:
        name = ctypes.create_unicode_buffer(64)
        if not user.GetUserObjectInformationW(handle, 2, name, ctypes.sizeof(name), None) or name.value != 'Default':
            return 'desktop-locked'
    finally:
        user.CloseDesktop(handle)


def run(payload):
    if set(payload) != {'action'}:
        return {'ok': False, 'reason': 'invalid-action'}
    if issue := desktop_issue():
        return {'ok': False, 'reason': issue}
    action = payload['action']
    if isinstance(action, str) and action in DISPLAY_POWER:
        posted = ctypes.windll.user32.PostMessageW(0xFFFF, 0x0112, 0xF170, DISPLAY_POWER[action])
        return {'ok': True} if posted else {'ok': False, 'reason': 'display-request-failed'}
    from cloud_client.windows_power import ACTIONS as POWER_ACTIONS, run as power_action
    if action in POWER_ACTIONS:
        return power_action(action)
    system = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32'
    destinations = {key: path for key, path in {'calculator': system / 'calc.exe', 'notepad': system / 'notepad.exe'}.items()
                    if path.is_file()}
    steam = installed_executable(steam_paths(), {'steam.exe'})
    if steam:
        destinations['steam'] = steam
    opera = installed_executable(opera_gx_paths(), {'opera.exe', 'operagx.exe', 'launcher.exe'})
    if opera:
        destinations['youtube'] = opera
    if action == 'catalog':
        return {'ok': True, 'actions': [*destinations, *MEDIA, *DISPLAY_POWER]}
    if isinstance(action, str) and action in destinations:
        if action == 'youtube':
            subprocess.Popen([destinations[action], YOUTUBE])
        else:
            os.startfile(destinations[action])
        return {'ok': True}
    if isinstance(action, str) and action in MEDIA:
        key = MEDIA[action]
        ctypes.windll.user32.keybd_event(key, 0, 0, 0)
        ctypes.windll.user32.keybd_event(key, 0, 2, 0)
        return {'ok': True}
    return {'ok': False, 'reason': 'not-installed-or-unsupported'}
