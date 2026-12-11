"""Core Audio and per-source GSMTC controls for the interactive Windows worker."""

import base64
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import psutil

from cloud_client.windows_deck import console_session_issue

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'windows_media_session.ps1'
PLAYBACK = {'play': 'Play', 'pause': 'Pause', 'next': 'Next', 'previous': 'Previous'}


def key(kind, value):
    return sha256(f'{kind}:{value}'.encode()).hexdigest()[:24]


@lru_cache(maxsize=48)
def icon(executable):
    try:
        import win32gui
        import win32ui
        from PIL import Image
    except ImportError:
        return None
    large, small = win32gui.ExtractIconEx(executable, 0, 1)
    if not large and not small:
        return None
    screen = win32gui.GetDC(0)
    dc = win32ui.CreateDCFromHandle(screen)
    memory = dc.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap()
    try:
        bitmap.CreateCompatibleBitmap(dc, 32, 32)
        previous = memory.SelectObject(bitmap)
        try:
            memory.FillSolidRect((0, 0, 32, 32), 0x30251A)
            win32gui.DrawIconEx(memory.GetSafeHdc(), 0, 0, (large or small)[0], 32, 32, 0, 0, 3)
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
        for handle in set(large + small):
            win32gui.DestroyIcon(handle)


def player_command(action, source=None, deadline=None):
    powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    args = [powershell, '-NoProfile', '-NonInteractive', '-File', SCRIPT, '-Action', action]
    if source is not None:
        args += ['-SourceId', source]
    if deadline is not None:
        args += ['-ExpiresAt', str(int((time.time() + deadline - time.monotonic()) * 1000))]
    result = subprocess.run(args, capture_output=True, text=True, timeout=5,
                            creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    return json.loads(result.stdout)


def audio_rows():
    from comtypes import COMError
    from pycaw.pycaw import AudioSession, AudioUtilities, IAudioSessionControl2

    for flow, kind in ((0, 'output'), (1, 'microphone')):
        enumerator = AudioUtilities.GetDeviceEnumerator()
        try:
            default = enumerator.GetDefaultAudioEndpoint(flow, 1).GetId()
        except COMError:
            default = None
        for endpoint in AudioUtilities.GetAllDevices(data_flow=flow, device_state=1)[:12]:
            try:
                yield ({'id': key(kind, endpoint.id), 'name': endpoint.FriendlyName or kind,
                        'kind': kind, 'default': endpoint.id == default}, endpoint.EndpointVolume, endpoint.id)
                if kind != 'output':
                    continue
                sessions = endpoint.AudioSessionManager.GetSessionEnumerator()
                for index in range(min(sessions.GetCount(), 32)):
                    session = AudioSession(sessions.GetSession(index).QueryInterface(IAudioSessionControl2))
                    try:
                        process = session.Process
                        if not process or session.State == 2:
                            continue
                        name = process.name()
                        filename = process.exe()
                    except psutil.Error:
                        continue
                    title = 'Opera GX' if name.lower() == 'opera.exe' and 'opera gx' in filename.lower() else name.removesuffix('.exe')
                    item = {'id': key('application', endpoint.id + session.InstanceIdentifier),
                            'name': title, 'kind': 'application', 'active': session.State == 1,
                            'endpoint': endpoint.FriendlyName or 'Output'}
                    if session.State == 1 or title.lower() in ('spotify', 'opera gx'):
                        try:
                            if image := icon(filename):
                                item['icon'] = image
                        except Exception:
                            pass
                    yield item, session.SimpleAudioVolume, None
            except (COMError, OSError):
                continue


def read_volume(control, endpoint):
    value = control.GetMasterVolumeLevelScalar() if endpoint else control.GetMasterVolume()
    return {'volume': round(value * 100), 'muted': bool(control.GetMute())}


def select_endpoint(action, item, endpoint):
    from comtypes import COMError
    from pycaw.constants import ERole
    from pycaw.pycaw import AudioUtilities

    expected = 'output' if action == 'select-output' else 'microphone'
    if not endpoint or item['kind'] != expected:
        return {'ok': False, 'reason': 'endpoint-kind-mismatch'}
    try:
        AudioUtilities.SetDefaultDevice(endpoint, [ERole.eMultimedia])
        current = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(0 if expected == 'output' else 1, 1)
        if current.GetId() != endpoint:
            return {'ok': False, 'reason': 'endpoint-readback-failed'}
        return {'ok': True, 'selected': item['id']}
    except (AttributeError, COMError, OSError):
        return {'ok': False, 'reason': 'device-selection-unavailable'}


def run(payload, deadline):
    if issue := console_session_issue():
        return {'ok': False, 'reason': issue}
    import comtypes
    from comtypes import COMError
    action = payload['action']
    if action not in ('list', 'volume', 'mute', 'select-output', 'select-microphone', *PLAYBACK):
        return {'ok': False, 'reason': 'invalid-action'}
    if action == 'volume' and (type(payload.get('value')) is not int or not 0 <= payload['value'] <= 100):
        return {'ok': False, 'reason': 'invalid-action'}
    if action == 'mute' and type(payload.get('value')) is not bool:
        return {'ok': False, 'reason': 'invalid-action'}
    if action == 'list' or action in PLAYBACK:
        print('mixer-stage:playback', file=sys.stderr, flush=True)
        try:
            sources = player_command('List')
        except (OSError, ValueError, subprocess.SubprocessError):
            sources = None
        if action in PLAYBACK:
            if sources is None:
                return {'ok': False, 'reason': 'media-provider-unavailable'}
            matches = [row['source_id'] for row in sources or [] if key('player', row['source_id']) == payload['target']]
            if time.monotonic() >= deadline:
                return {'ok': False, 'reason': 'expired'}
            if len(matches) > 1:
                return {'ok': False, 'reason': 'player-ambiguous'}
            if len(matches) != 1:
                return {'ok': False, 'reason': 'player-not-controllable'}
            try:
                result = player_command(PLAYBACK[action], matches[0], deadline)
                if result.get('acknowledged') is not True:
                    return {'ok': False, 'reason': 'player-not-controllable'}
                return {'ok': True, 'playback': result.get('playback')}
            except (OSError, ValueError, subprocess.SubprocessError):
                return {'ok': False, 'reason': 'player-not-controllable'}
    comtypes.CoInitialize()
    print('mixer-stage:core-audio', file=sys.stderr, flush=True)
    try:
        rows = []
        for item, control, endpoint in audio_rows():
            if action == 'list':
                try:
                    rows.append({**item, **read_volume(control, endpoint)})
                except COMError:
                    continue
            elif item['id'] == payload['target']:
                if time.monotonic() >= deadline:
                    return {'ok': False, 'reason': 'expired'}
                if action.startswith('select-'):
                    return select_endpoint(action, item, endpoint)
                try:
                    if action == 'volume':
                        setter = control.SetMasterVolumeLevelScalar if endpoint else control.SetMasterVolume
                        setter(payload['value'] / 100, None)
                    else:
                        control.SetMute(payload['value'], None)
                    actual = read_volume(control, endpoint)
                    if action == 'mute' and actual['muted'] != payload['value']:
                        return {'ok': False, 'reason': 'audio-control-rejected'}
                    return {'ok': True, **actual}
                except (COMError, OSError):
                    return {'ok': False, 'reason': 'audio-control-rejected'}
        if action != 'list':
            return {'ok': False, 'reason': 'audio-target-gone'}
        players = []
        print('mixer-stage:result', file=sys.stderr, flush=True)
        for row in sources or []:
            source = row['source_id']
            if source == 'Spotify.exe' or source.startswith('OperaSoftware.OperaGXWebBrowser.'):
                players.append({'id': key('player', source), 'name': 'Spotify' if source == 'Spotify.exe' else 'Opera GX',
                                'playback': row['playback'], 'ambiguous': sum(s['source_id'] == source for s in sources) != 1,
                                'controls': [action for action in PLAYBACK if row.get(action) is True]})
        rows.sort(key=lambda item: (item['kind'] == 'application', not item.get('default', False),
                                    not item.get('active', False), item['name'].casefold(), item['id']))
        return {'ok': True, 'rows': rows[:32], 'players': players[:8], 'playback_available': sources is not None}
    finally:
        comtypes.CoUninitialize()


if __name__ == '__main__':
    request = json.load(sys.stdin)
    print(json.dumps(run(request['payload'], request['deadline']), ensure_ascii=True), flush=True)
