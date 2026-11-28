"""Prepare private export packages and persist a local review queue."""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageOps

from .reel_factory import execute, read, write


def prepare(root, job, request):
    words = request.casefold()
    ident = re.search(r'\brun (\d{8}-\d{6}-[a-f0-9]{8})\b', words)
    if not ident:
        raise ValueError('Provide the passed source run ID, such as “Prepare Instagram export for run …”.')
    from .orchestration import _run_dir, artifact
    source = _run_dir(root, ident.group(1))
    trace = read(source / 'trace.json')
    family = trace['workflow']
    if trace['status'] != 'passed' or family not in ('reel', 'anime-edit', 'video-factory', 'music'):
        raise ValueError('Choose a passed Reel, Anime Edit, Video or Music Factory run.')
    product = 'digital music product' in words
    platforms = [name for name in ('instagram', 'youtube') if name in words]
    target = ('digital-music-product' if product else 'distribution') if family == 'music' else 'video-export'
    if family != 'music' and not platforms:
        raise ValueError('Name Instagram, YouTube or both for a video export.')
    if family == 'music' and platforms:
        raise ValueError('Request music distribution or a digital music product for an audio run.')
    media = artifact(root, ident.group(1), 'output')
    rights = []
    if family == 'anime-edit':
        rights = read(media.parent / 'edit-timeline.json')['sources']
    if family == 'music':
        rights = read(media.parent / 'music-provenance.json')['rights']
    if family == 'reel' and (media.parent / 'footage.json').is_file():
        rights = read(media.parent / 'footage.json')['rights']
    if any('export' not in item['scope'] for item in rights):
        raise ValueError('The source rights allow editing only. Add export permission for each asset before packaging.')
    if family == 'reel':
        script = read(media.parent / 'reel-props.json')
        title = script['title']
        description = ' '.join(shot['heading'] for shot in script['scenes'])
    else:
        title = {'music': 'Original Studio Preview', 'anime-edit': 'Original Edit',
                 'video-factory': 'JARVIS Animated Episode'}[family]
        description = 'Local review export'
    metadata = {'source_run': source.name, 'source_workflow': family, 'target': target,
                'platforms': platforms, 'title': title, 'draft_description': description,
                'asset_credits': [{'credit': item['credit'], 'basis': item['evidence']} for item in rights],
                'status': 'prepared_for_manual_review', 'publish_status': 'local_only',
                'checklist': ['Review media, rights and required credits', 'Complete destination metadata',
                              'Approve the export separately before posting or distribution']}
    files = {'video.mp4' if family != 'music' else 'master.wav': media}
    if (source / 'trend-evidence.json').is_file():
        evidence = artifact(root, ident.group(1), 'trend')
        if not read(evidence).get('social_posts'):
            files['trend-evidence.json'] = evidence
    if family == 'reel' and (source / 'captions.json').is_file():
        files['captions.json'] = source / 'captions.json'
    if family == 'music':
        image = artifact(root, ident.group(1), 'image')
        art = job / 'cover.jpg'
        with Image.open(image) as cover:
            ImageOps.fit(cover.convert('RGB'), (3000, 3000), Image.Resampling.LANCZOS).save(art, quality=91)
        files['cover.jpg'] = art
        qa = read(media.parent / 'master-qa.json')
        metadata['audio_qa'] = {key: qa[key] for key in ('duration_seconds', 'peak_dbfs', 'bpm',
                                                        'bpm_requested', 'tempo_review') if key in qa}
        metadata['artwork_review'] = 'Draft square art, upscaled from the Image Factory derivative'
        if product:
            player = job / 'preview.mp3'
            execute(['ffmpeg', '-v', 'error', '-nostdin', '-i', media, '-t', '12', '-codec:a',
                     'libmp3lame', '-b:a', '192k', player], job / 'export.log', 45)
            files['preview.mp3'] = player
    for name, path in files.items():
        if not path.is_file() or path.resolve() != path or not path.is_relative_to(root):
            raise ValueError(f'An export input is unavailable or outside the workspace: {name}.')
    with media.open('rb') as stream:
        metadata['media_sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
    report = write(job / 'export.json', metadata)
    with ZipFile(job / 'export.zip', 'x', ZIP_DEFLATED) as archive:
        for name, source_file in files.items():
            archive.write(source_file, name)
        archive.write(report, 'metadata.json')
    queue = root / 'var' / 'social-export-queue'
    if queue.resolve() != queue:
        raise ValueError('The local export queue resolves outside the workspace.')
    queue.mkdir(exist_ok=True)
    write(queue / f'{job.name}.json', {**metadata, 'package': (job / 'export.zip').relative_to(root).as_posix()})
    return report
