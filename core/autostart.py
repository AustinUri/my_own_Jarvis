from __future__ import annotations

import os
from pathlib import Path
import subprocess
from xml.etree import ElementTree

TASK_NAME = 'JarvisV28AwayMode'


def _task_command(*args):
    executable = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'schtasks.exe'
    return subprocess.run([str(executable), *args], capture_output=True,
                          creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)


def desktop_task_enabled(app_dir: Path) -> bool | None:
    if os.name != 'nt':
        return None
    try:
        result = _task_command('/Query', '/TN', TASK_NAME, '/XML')
        if result.returncode == 0:
            task = ElementTree.fromstring(result.stdout.decode('oem', errors='replace'))
            working_dir = task.findtext('.//{*}Exec/{*}WorkingDirectory')
            settings = task.findtext('./{*}Settings/{*}Enabled', 'true')
            if working_dir and Path(working_dir) == app_dir:
                return settings == 'true'
    except (OSError, subprocess.TimeoutExpired, ElementTree.ParseError):
        pass
    return None


def set_autostart(enabled: bool, app_dir: Path) -> tuple[bool, str]:
    if os.name != 'nt':
        return False, 'Autostart can only be managed automatically on Windows.'
    script = app_dir / 'scripts' / ('enable_autostart.ps1' if enabled else 'disable_autostart.ps1')
    try:
        current = desktop_task_enabled(app_dir)
        if current is None and enabled:
            installer = app_dir / 'scripts' / 'enable_away_mode.ps1'
            powershell = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'powershell.exe'
            result = subprocess.run(
                [str(powershell), '-NoProfile', '-NonInteractive', '-File', str(installer), '-DesktopOnly'],
                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=15,
            )
            updated = result.returncode == 0
        elif current is None:
            updated = False
        else:
            result = _task_command('/Change', '/TN', TASK_NAME, '/ENABLE' if enabled else '/DISABLE')
            updated = result.returncode == 0
        if updated:
            if enabled:
                return True, 'JARVIS will open when you sign in to Windows.'
            return True, 'JARVIS desktop startup disabled. The Oracle worker is managed separately.'
    except (OSError, subprocess.TimeoutExpired):
        pass
    return False, f'Could not update the Windows task. Run {script} from PowerShell.'
