"""Inventory and launch identifiers resolved entirely on the signed-in Windows host."""

import base64
import ctypes
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from cloud_client.windows_deck import desktop_issue, installed_executable, steam_paths
from core.windows_startup import state_directory

PACKAGED = re.compile(r'[A-Za-z0-9.-]+_[A-Za-z0-9]+![A-Za-z0-9._-]+')
GAME_URI = re.compile(r'steam://rungameid/([1-9][0-9]{0,9})')
CATALOG_TTL = 60
BLOCKED = frozenset({
    'cmd.exe', 'powershell.exe', 'pwsh.exe', 'wscript.exe', 'cscript.exe', 'mshta.exe', 'rundll32.exe',
    'reg.exe', 'regedit.exe', 'regsvr32.exe', 'msiexec.exe', 'control.exe', 'schtasks.exe',
    'runas.exe', 'wt.exe', 'windowsterminal.exe', 'python.exe', 'pythonw.exe', 'node.exe', 'bash.exe',
})


def local_exe(value):
    if not value or not isinstance(value, str):
        return None
    path = Path(value)
    if path.suffix.casefold() != '.exe' or path.name.casefold() in BLOCKED:
        return None
    return installed_executable([path], {path.name.casefold()})


def app_key(kind, target):
    return sha256(f'{kind}:{str(target).casefold()}'.encode()).hexdigest()[:24]


def steam_games(steam):
    root = steam.parent
    libraries = [root]
    index = root / 'steamapps/libraryfolders.vdf'
    if index.is_file():
        for match in re.findall(r'"path"\s*"([^"\r\n]+)"', index.read_text(encoding='utf-8-sig', errors='replace')):
            path = Path(match.replace('\\\\', '\\'))
            if path.is_absolute() and not path.drive.startswith('\\\\') and path.is_dir():
                libraries.append(path.resolve())
    for library in dict.fromkeys(libraries):
        for manifest in (library / 'steamapps').glob('appmanifest_*.acf'):
            try:
                data = dict(re.findall(r'"(appid|name|StateFlags|installdir)"\s*"([^"\r\n]+)"',
                                       manifest.read_text(encoding='utf-8-sig', errors='replace')))
            except OSError:
                continue
            ident = data.get('appid', '')
            folder = data.get('installdir', '')
            flags = data.get('StateFlags', '')
            if (not re.fullmatch(r'[1-9][0-9]{0,9}', ident) or manifest.stem != 'appmanifest_' + ident
                    or not flags.isdecimal() or not int(flags) & 4 or folder in ('.', '..')
                    or not folder or any(ch in folder for ch in '\\/:')):
                continue
            common = (library / 'steamapps/common').resolve()
            installed = (common / folder).resolve()
            if installed.parent == common and installed.is_dir() and data.get('name'):
                yield ident, data['name'], installed


def inventory():
    from win32com.client import Dispatch

    steam = installed_executable(steam_paths(), {'steam.exe'})
    games = {ident: (name, folder) for ident, name, folder in steam_games(steam)
             if name.casefold() != 'steamworks common redistributables'} if steam else {}
    entries = {}

    def add(kind, target, name, shell_path, folder=None):
        opaque = app_key(kind, target)
        entries.setdefault(opaque, (kind, target, name[:100], shell_path, folder))

    for item in Dispatch('Shell.Application').NameSpace('shell:AppsFolder').Items():
        name, shell_path = item.Name, item.Path
        if not name or not shell_path:
            continue
        game = GAME_URI.fullmatch(shell_path)
        if game and game[1] in games:
            add('game', game[1], games[game[1]][0], shell_path, games[game[1]][1])
        elif PACKAGED.fullmatch(shell_path) and not shell_path.lower().startswith('microsoft.windowsterminal_'):
            add('packaged', shell_path, name, shell_path)
        elif executable := local_exe(item.ExtendedProperty('System.Link.TargetParsingPath') or shell_path):
            add('desktop', executable, name, shell_path)
    for ident, (name, folder) in games.items():
        add('game', ident, name, f'steam://rungameid/{ident}', folder)
    return entries, steam


@lru_cache(maxsize=384)
def shell_icon(shell_path):
    import win32gui
    import win32ui
    from PIL import Image
    from win32com.shell import shell, shellcon

    try:
        pidl, _ = shell.SHParseDisplayName('shell:AppsFolder\\' + shell_path, 0)
        _, (handle, *_) = shell.SHGetFileInfo(pidl, 0, shellcon.SHGFI_PIDL | shellcon.SHGFI_ICON | shellcon.SHGFI_SMALLICON)
        if not handle:
            return None
    except Exception:
        return None
    screen = win32gui.GetDC(0)
    dc = win32ui.CreateDCFromHandle(screen)
    memory = dc.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap()
    try:
        bitmap.CreateCompatibleBitmap(dc, 32, 32)
        previous = memory.SelectObject(bitmap)
        try:
            memory.FillSolidRect((0, 0, 32, 32), 0x2e2010)
            win32gui.DrawIconEx(memory.GetSafeHdc(), 0, 0, handle, 32, 32, 0, 0, 3)
            image = Image.frombytes('RGB', (32, 32), bitmap.GetBitmapBits(True), 'raw', 'BGRX')
            output = BytesIO()
            image.save(output, 'PNG')
            return base64.b64encode(output.getvalue()).decode('ascii')
        finally:
            memory.SelectObject(previous)
    finally:
        memory.DeleteDC()
        win32gui.ReleaseDC(0, screen)
        win32gui.DeleteObject(bitmap.GetHandle())
        win32gui.DestroyIcon(handle)


def package_identity(pid):
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return ''
    try:
        buffer = ctypes.create_unicode_buffer(512)
        count = ctypes.c_uint(len(buffer))
        result = kernel.GetApplicationUserModelId(ctypes.c_void_p(handle), ctypes.byref(count), buffer)
        return buffer.value if result == 0 else ''
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def focus(kind, target, folder):
    import psutil
    import win32gui
    import win32process

    windows = []

    def matches(hwnd):
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if kind == 'packaged':
            return package_identity(pid).casefold() == target.casefold()
        try:
            executable = Path(psutil.Process(pid).exe()).resolve()
            return executable.is_relative_to(folder) if kind == 'game' else executable == target
        except (OSError, psutil.Error):
            return False

    def collect(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd) or not win32gui.GetWindowTextLength(hwnd):
            return
        children = []
        if kind == 'packaged':
            win32gui.EnumChildWindows(hwnd, lambda child, _: children.append(child) or True, None)
        if any(matches(candidate) for candidate in [hwnd, *children]):
            windows.append(hwnd)

    win32gui.EnumWindows(collect, None)
    if not windows:
        return {'ok': False, 'reason': 'app-window-not-found'}
    if win32gui.GetForegroundWindow() in windows:
        return {'ok': True}
    hwnd = windows[0]
    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, 9)
    try:
        win32gui.SetForegroundWindow(hwnd)
    except Exception:
        pass
    # Foreground activation may be delivered on the target window's input queue.
    for _ in range(6):
        if win32gui.GetForegroundWindow() in windows:
            return {'ok': True}
        time.sleep(0.05)
    try:
        win32gui.FlashWindowEx(hwnd, 2, 3, 0)
    except Exception:
        return {'ok': False, 'reason': 'app-focus-denied'}
    return {'ok': False, 'reason': 'app-focus-attention'}


def read_catalog(path, now):
    try:
        age = now - path.stat().st_mtime
        if 0 <= age < CATALOG_TTL:
            value = json.loads(path.read_text(encoding='utf-8'))
            if isinstance(value, list):
                return value
    except (OSError, ValueError):
        pass
    return None


def write_catalog(path, items):
    pending = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, encoding='utf-8', mode='w', delete=False) as file:
            pending = Path(file.name)
            json.dump(items, file, ensure_ascii=True)
        pending.replace(path)
    except OSError:
        if pending is not None:
            pending.unlink(missing_ok=True)


def run(payload, deadline=None):
    import pythoncom

    action = payload.get('action')
    if action not in ('apps-catalog', 'app-launch', 'app-focus') or set(payload) != (
            {'action'} if action == 'apps-catalog' else {'action', 'target'}):
        return {'ok': False, 'reason': 'invalid-action'}
    if issue := desktop_issue():
        return {'ok': False, 'reason': issue}
    if action == 'apps-catalog':
        cache = state_directory() / 'deck-app-catalog-v1.json'
        if (cached := read_catalog(cache, time.time())) is not None:
            return {'ok': True, 'apps': cached}
    else:
        # Steam manifests can resolve a game without waiting on the Windows Shell.
        steam = installed_executable(steam_paths(), {'steam.exe'})
        for ident, name, folder in steam_games(steam) if steam else ():
            if name.casefold() == 'steamworks common redistributables' or app_key('game', ident) != payload['target']:
                continue
            if deadline is not None and time.monotonic() >= deadline:
                return {'ok': False, 'reason': 'expired'}
            if action == 'app-focus':
                return focus('game', ident, folder)
            subprocess.Popen([steam, '--', f'steam://rungameid/{ident}'], cwd=steam.parent,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {'ok': True}
    pythoncom.CoInitialize()
    try:
        entries, steam = inventory()
        if action == 'apps-catalog':
            items = [
                {'id': ident, 'name': name, 'kind': kind, 'icon': shell_icon(source)}
                for ident, (kind, _, name, source, _) in sorted(entries.items(), key=lambda item: item[1][2].casefold())
            ]
            write_catalog(cache, items)
            return {'ok': True, 'apps': items}
        if deadline is not None and time.monotonic() >= deadline:
            return {'ok': False, 'reason': 'expired'}
        item = entries.get(payload['target'])
        if item is None:
            return {'ok': False, 'reason': 'app-not-discovered'}
        kind, target, _, _, folder = item
        if action == 'app-focus':
            return focus(kind, target, folder)
        if kind == 'game':
            return {'ok': False, 'reason': 'app-not-discovered'}
        if kind == 'packaged':
            explorer = Path(os.environ['SystemRoot']) / 'explorer.exe'
            subprocess.Popen([explorer, 'shell:AppsFolder\\' + target], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            os.startfile(target)
        return {'ok': True}
    finally:
        pythoncom.CoUninitialize()


if __name__ == '__main__':
    request = json.load(sys.stdin)
    print(json.dumps(run(request['payload'], request['deadline']), ensure_ascii=True), flush=True)
