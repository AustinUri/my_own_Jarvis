"""Read local edit inputs whose use the workspace owner has documented."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re


VIDEO = {'.mp4', '.mov', '.mkv', '.webm', '.png', '.jpg', '.webp'}
AUDIO = {'.wav', '.mp3', '.flac', '.m4a'}


def authorized(root, name, *, scope='edit', extra_extensions=(), maximum=500 * 1024 * 1024):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,48}', name):
        raise ValueError('Use a lowercase media project name containing letters, numbers or hyphens.')
    inbox = root / 'var' / 'media-inbox'
    project = inbox / name
    manifest = project / 'rights.json'
    if manifest.resolve() != manifest or not manifest.is_file() or manifest.stat().st_size > 32_000:
        raise ValueError(f'Create var/media-inbox/{name}/rights.json with permission records before using those assets.')
    data = json.loads(manifest.read_text(encoding='utf-8'))
    rows = data.get('assets') if isinstance(data, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= 12:
        raise ValueError('The rights manifest needs between one and twelve media records.')
    verified = []
    for row in rows:
        file = row.get('file', '') if isinstance(row, dict) else ''
        if not isinstance(file, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._-]{1,95}', file):
            raise ValueError('Use a simple filename inside the selected media project.')
        path = project / file
        if (path.resolve() != path or path.suffix.lower() not in VIDEO | AUDIO | set(extra_extensions)
                or not path.is_file() or not 0 < path.stat().st_size <= maximum):
            raise ValueError(f'Unsupported, missing or oversized media file: {file}.')
        if (row.get('authorization') not in ('owned', 'licensed') or not isinstance(row.get('scope'), list)
                or scope not in row['scope'] or not str(row.get('credit', '')).strip()
                or not str(row.get('evidence', '')).strip()):
            raise ValueError(f'Add ownership or license evidence permitting {scope} for {file}. Attribution is recorded separately.')
        with path.open('rb') as stream:
            sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        if row.get('sha256') != sha:
            raise ValueError(f'Update the rights record for the current bytes of {file}.')
        verified.append({'path': path.relative_to(root).as_posix(), 'sha256': sha,
                         'credit': str(row['credit'])[:200], 'evidence': str(row['evidence'])[:400],
                         'scope': row['scope'], 'type': 'audio' if path.suffix.lower() in AUDIO else 'visual'})
    return verified
