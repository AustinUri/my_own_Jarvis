"""Collect redacted workstation signals without reading provider credentials."""

from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

import psutil

from cloud_client.api import DEFAULT_CLOUD_BASE_URL, NoRedirect, load_cloud_token
from core.resource_governor import ResourceGovernor

PUBLISHER = 'uri-windows-management'
TAIL_BYTES = 512 * 1024
TASKS = {'task_started': 'running', 'task_complete': 'completed', 'turn_aborted': 'interrupted'}


def stamp(value):
    try:
        result = (datetime.fromtimestamp(value, timezone.utc) if type(value) in (int, float)
                  else datetime.fromisoformat(value.replace('Z', '+00:00')))
        return result.astimezone(timezone.utc) if result.tzinfo else None
    except (AttributeError, ValueError, OverflowError, OSError, TypeError):
        return None


def windows(values):
    result = []
    for name in ('primary', 'secondary'):
        item = values.get(name)
        if not isinstance(item, dict):
            continue
        used = item.get('used_percent')
        if type(used) not in (float, int) or not math.isfinite(used) or not 0 <= used <= 100:
            continue
        reset = stamp(item.get('resets_at'))
        minutes = item.get('window_minutes')
        result.append({'window':name, 'used_percent':used, 'resets_at':reset.isoformat() if reset else None,
                       'window_minutes':minutes if type(minutes) is int and 0 < minutes <= 525600 else None})
    return result


def codex_summary(root, now):
    if not root.is_dir():
        return None, None
    paths = []
    for delta in range(30):
        date = now.astimezone().date() - timedelta(days=delta)
        day = root / date.strftime('%Y/%m/%d')
        try:
            for path in day.glob('*.jsonl'):
                if path.is_file() and path.resolve() == path:
                    paths.append((path.stat().st_mtime, path))
        except OSError:
            continue
    quota, latest_time = None, None
    counts = dict.fromkeys(TASKS.values(), 0)
    observed_tasks = False
    for _, path in sorted(paths, reverse=True)[:12]:
        task_time, task = None, None
        try:
            with path.open('rb') as stream:
                stream.seek(max(0, path.stat().st_size-TAIL_BYTES))
                lines = stream.read(TAIL_BYTES).splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            try:
                row = json.loads(line)
                data = row.get('payload')
                if row.get('type') != 'event_msg' or not isinstance(data, dict):
                    continue
                seen = stamp(row.get('timestamp'))
                if not seen or seen > now:
                    continue
                event = data.get('type')
                if task is None and isinstance(event, str) and event in TASKS:
                    task_time, task = seen, TASKS[event]
                limits = data.get('rate_limits')
                if (event == 'token_count' and isinstance(limits, dict)
                        and limits.get('limit_id') in (None, 'codex') and (latest_time is None or seen > latest_time)):
                    readings = windows(limits)
                    if readings:
                        latest_time = seen
                        quota = {'source':'codex-local-log','observed_at':seen.isoformat(),'windows':readings}
            except (ValueError, AttributeError):
                continue
        if task_time:
            observed_tasks = True
            if now-task_time < timedelta(minutes=15):
                counts[task] += 1
    return quota, counts if observed_tasks else None


def claude_quota(path, now):
    """Opt-in operator transcription of Claude Code /usage. Do not access OAuth files."""
    try:
        if path.resolve() != path or path.stat().st_size > 4096:
            return None
        data = json.loads(path.read_text(encoding='utf-8'))
        seen = stamp(data.get('observed_at'))
        readings = windows(data)
        if seen and seen <= now and readings:
            return {'source':'claude-operator-snapshot','observed_at':seen.isoformat(),'windows':readings}
    except (OSError, ValueError, AttributeError):
        pass
    return None


def snapshot():
    now = datetime.now(timezone.utc)
    root = Path(os.getenv('CODEX_HOME') or Path.home()/'.codex').resolve()/'sessions'
    codex, tasks = codex_summary(root, now)
    local = Path(os.getenv('LOCALAPPDATA') or Path.home()).resolve()/'Jarvis'
    processes = sum(1 for proc in psutil.process_iter(['name', 'status'])
                    if (proc.info['name'] or '').casefold() in ('claude', 'claude.exe')
                    and proc.info['status'] != psutil.STATUS_ZOMBIE)
    cpu = round(psutil.cpu_percent(interval=0.15), 1)
    hardware = ResourceGovernor(None).snapshot()
    return {'sampled_at':now.isoformat(),'cpu':cpu,'ram':hardware.ram,
            'gpu':hardware.gpu_util,'vram_used_mb':hardware.vram_used_mb,'vram_total_mb':hardware.vram_total_mb,
            'codex':codex,'codex_tasks':tasks,'claude':claude_quota(local/'claude-usage.json',now),
            'claude_processes':processes}


def publish():
    if not publishing_enabled():
        return
    explicit = os.getenv('JARVIS_MONITOR_TOKEN_FILE')
    path = (Path(explicit) if explicit else
            Path(os.getenv('LOCALAPPDATA') or Path.home())/'Jarvis'/'management-token.txt')
    try:
        bearer = load_cloud_token(path)
        req = Request(DEFAULT_CLOUD_BASE_URL+'/api/v1/monitoring/'+PUBLISHER,
                      method='PUT', data=json.dumps(snapshot(), allow_nan=False).encode(),
                      headers={'Authorization':'Bearer '+bearer,'Content-Type':'application/json'})
        with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=8):
            pass
    except (OSError, RuntimeError, ValueError, psutil.Error):
        # Monitoring must not interrupt the existing worker or log credentials.
        return


def publishing_enabled():
    setting = os.getenv('JARVIS_MONITOR_PUBLISH')
    if setting is not None:
        return setting == '1'
    if os.name == 'nt':
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
                return winreg.QueryValueEx(key, 'JARVIS_MONITOR_PUBLISH')[0] == '1'
        except OSError:
            pass
    return False
