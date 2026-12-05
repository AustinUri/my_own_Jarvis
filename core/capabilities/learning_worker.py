"""Launch the pinned Harness² adapter with no inherited credentials."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Lock
from zipfile import ZipFile

from . import learning_contract as contract, skill_composer
from core.gaming_mode import require_local_ai_available

_EXPERIMENT = Lock()


def run(payload, root):
    if not _EXPERIMENT.acquire(blocking=False):
        return {'ok': False, 'error': 'learning-worker-busy'}
    try:
        return _run(payload, root)
    finally:
        _EXPERIMENT.release()


def _run(payload, root):
    mode, flags = payload.get('mode'), payload.get('flags')
    if mode not in contract.RUNS or not contract.valid_flags(flags):
        return {'ok': False, 'error': 'invalid-learning-request'}
    archive = root / 'var' / 'harness2-pinned.zip'
    python = shutil.which('py.exe')
    if not python or not archive.is_file():
        return {'ok': False, 'error': 'install-pinned-harness2'}
    model = os.getenv('JARVIS_WINDOWS_AI_MODEL', 'jarvis-qwen')
    if not re.fullmatch(r'[a-zA-Z0-9._:/-]{1,100}', model):
        return {'ok': False, 'error': 'local-model-not-configured'}
    require_local_ai_available()
    try:
        items, guidance = skill_composer.instruction_context(('pricing-strategy/pricing-strategy',), budget=500)
    except (OSError, ValueError):
        return {'ok': False, 'error': 'reviewed-learning-skill-unavailable'}
    with archive.open('rb') as source:
        if hashlib.file_digest(source, 'sha256').hexdigest() != contract.ARCHIVE_SHA256:
            return {'ok': False, 'error': 'harness2-integrity-check-failed'}
        source.seek(0)
        with TemporaryDirectory(prefix='jarvis-learning-') as folder, ZipFile(source) as bundle:
            sandbox = Path(folder)
            bundle.extractall(sandbox)
            script = sandbox / 'experiment.py'
            shutil.copyfile(Path(__file__).with_name('learning_experiment.py'), script)
            shutil.copyfile(Path(contract.__file__), sandbox / 'learning_contract.py')
            env = {key: os.environ[key] for key in ('SystemRoot', 'WINDIR') if key in os.environ}
            env.update(TEMP=folder, TMP=folder)
            try:
                result = subprocess.run(
                    [python, '-3.12', '-ISB', str(script)], cwd=sandbox, env=env,
                    input=json.dumps({'mode': mode, 'flags': flags, 'model': model,
                                      'guidance': guidance, 'skills': items}),
                    capture_output=True, text=True, encoding='utf-8', timeout=190,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                if result.returncode == 0:
                    return json.loads(result.stdout.splitlines()[-1])
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass
    return {'ok': False, 'error': 'harness2-worker-failed'}
