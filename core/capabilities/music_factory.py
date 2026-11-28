"""Generate and master local original music or rights-scoped edits."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from urllib.error import URLError
from urllib.parse import urlsplit

from .anime_edit import original_rhythm
from .image_factory import _read, hardware, produce
from .media_assets import authorized
from .reel_factory import execute, read, write


def _style(request):
    text = request.casefold()
    genres = [name for name in ('phonk', 'edm', 'synthwave', 'house', 'jazz', 'ambient', 'pop') if name in text]
    decades = re.findall(r"\b(?:19[6-9]0s|20[0-2]0s|[6-9]0s)\b", text)
    tempo = re.search(r'\b(\d{2,3})\s*bpm\b', text)
    bpm = int(tempo.group(1)) if tempo else 142 if 'phonk' in genres else 125 if {'edm', 'house'} & set(genres) else 104
    if not 45 <= bpm <= 190:
        raise ValueError('Set a tempo between 45 and 190 BPM.')
    return genres, decades, bpm


def _ace(job, request, bpm, seconds, sources, seed, prior=None):
    endpoint = os.environ.get('JARVIS_ACESTEP_URL', '').rstrip('/')
    parts = urlsplit(endpoint)
    if (parts.scheme, parts.hostname, parts.path, parts.username, parts.password, parts.query, parts.fragment) != (
            'http', '127.0.0.1', '', None, None, '', ''):
        raise ValueError('Start an owner-operated ACE-Step 1.5 REST server on loopback and set JARVIS_ACESTEP_URL.')
    checkpoint = prior / 'ace-task.json' if prior else None
    saved = read(checkpoint) if checkpoint and checkpoint.is_file() else {}
    pending = saved.get('endpoint') == endpoint and saved.get('status') == 'pending'
    resources = hardware()
    offload = os.environ.get('JARVIS_ACESTEP_PROFILE') == 'offload'
    minimum = 3072 if offload else 4096
    if not pending and not any(gpu['vram_total_mib'] >= 4096 and gpu['vram_free_mib'] >= minimum
                               for gpu in resources['nvidia']):
        raise ValueError(f'Free {minimum} MiB of NVIDIA VRAM on a GPU with at least 4 GiB for ACE-Step.')
    if not pending and resources['ram_free_mib'] < 4096:
        raise ValueError('Free at least 4 GiB of system RAM for the local ACE-Step profile.')
    prompt = 'Original music. Avoid recognizable samples and artist imitation. ' + request[:800]
    lyrics = re.search(r'\blyrics:\s*(.+)$', request, re.I | re.S)
    payload = {'prompt': prompt, 'lyrics': lyrics.group(1)[:800] if lyrics else '[Instrumental]',
               'thinking': False, 'use_cot_caption': False, 'use_cot_language': False,
               'audio_duration': seconds, 'bpm': bpm, 'time_signature': '4',
               'audio_format': 'wav', 'inference_steps': 8, 'batch_size': 1,
               'seed': seed, 'use_random_seed': False, 'task_type': 'text2music'}
    if sources:
        payload.update(task_type='cover', src_audio_path=str(sources[0]))
    try:
        if pending:
            ident = saved.get('task_id', '')
        else:
            submitted = json.loads(_read(endpoint + '/release_task', maximum=24000, payload=payload))
            ident = (submitted.get('data') or {}).get('task_id', '')
        if not re.fullmatch(r'[0-9a-fA-F-]{36}', ident):
            raise ValueError('ACE-Step did not accept the job. Verify that the local model is initialized.')
        state = {'endpoint': endpoint, 'task_id': ident, 'status': 'pending'}
        write(job / 'ace-task.json', state)
        deadline = time.monotonic() + 480
        while time.monotonic() < deadline:
            data = json.loads(_read(endpoint + '/query_result', maximum=160000,
                                    payload={'task_id_list': [ident]})).get('data') or []
            row = next((item for item in data if item.get('task_id') == ident), {})
            if row.get('status') == 2:
                write(job / 'ace-task.json', {**state, 'status': 'failed'})
                raise ValueError('ACE-Step reported generation failure. Inspect its local log for model and memory errors.')
            if row.get('status') == 1:
                rendered = json.loads(row['result'])[0]
                location = urlsplit(rendered['file'])
                if location.scheme or location.netloc or location.path != '/v1/audio' or not location.query:
                    raise ValueError('ACE-Step returned an unexpected audio download route.')
                raw = job / 'ace-source.wav'
                raw.write_bytes(_read(endpoint + '/v1/audio?' + location.query, maximum=25_000_000, timeout=30))
                return raw, {'engine': 'ACE-Step 1.5',
                             'model': str(rendered.get('dit_model', 'ACE-Step DiT'))[:80],
                             'task_id': ident, 'source': 'local loopback', 'hardware': resources,
                             'profile': 'offload' if offload else 'standard'}
            time.sleep(2)
    except URLError:
        raise ValueError('ACE-Step could not be reached. Start the authorized local service and verify its model.') from None
    except (KeyError, TypeError, IndexError):
        raise ValueError('ACE-Step returned an invalid task response. Use the verified 1.5 REST API.') from None
    raise ValueError('ACE-Step exceeded its local time budget. Retry this workflow to check the same task.')


def produce_track(root, job, request, receipt, prior=None, *, creative_direction=''):
    genres, decades, bpm = _style(request)
    project = re.search(r'\bmedia project ([a-z0-9-]+)\b', request, re.I)
    sources, evidence = [], []
    if project:
        evidence = [row for row in authorized(root, project.group(1).lower()) if row['type'] == 'audio']
        if not evidence:
            raise ValueError('The media project has no authorized audio tracks.')
        for index, item in enumerate(evidence):
            imported = root / item['path']
            staged = job / f'authorized-{index}{imported.suffix.lower()}'
            shutil.copyfile(imported, staged)
            with staged.open('rb') as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != item['sha256']:
                    raise ValueError('An audio asset changed while copying its authorized version.')
            sources.append(staged)
    elif re.search(r'\bremix\b', request, re.I):
        raise ValueError('A remix requires an authorized media project and an audio permission record.')
    seed = int.from_bytes(hashlib.sha256((creative_direction or request).encode()).digest()[:3], 'big')
    length = re.search(r'\b(\d{1,3})\s*(?:-\s*)?seconds?\b', request, re.I)
    seconds = int(length.group(1)) if length else 18
    if not 10 <= seconds <= 60:
        raise ValueError('Use 10–60 seconds for a local music draft.')
    log = job / 'music.log'
    if 'procedural' in request.casefold():
        if sources:
            raise ValueError('Use ACE-Step or the authorized crossfade mode for supplied music.')
        raw = job / 'rhythm.wav'
        original_rhythm(raw, bpm, seconds, 'phonk' if 'phonk' in genres else 'cinematic')
        origin = {'engine': 'JARVIS procedural rhythm', 'model': '', 'source': 'original generated audio'}
    elif len(sources) >= 2:
        if len(sources) > 4:
            raise ValueError('Use up to four authorized tracks in a preview mix.')
        clips = []
        for i, src in enumerate(sources):
            clip = job / f'mix-source-{i}.wav'
            execute(['ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', src,
                     '-t', str(seconds / len(sources) + .8), '-ar', '44100', '-ac', '2', clip], log, 60)
            clips.append(clip)
        filters = []
        for i in range(1, len(clips)):
            left = '[0:a]' if i == 1 else f'[t{i-1}]'
            filters.append(f'{left}[{i}:a]acrossfade=d=0.8:c1=tri:c2=tri[t{i}]')
        raw = job / 'crossfade.wav'
        inputs = [arg for clip in clips for arg in ('-i', clip)]
        execute(['ffmpeg', '-v', 'error', '-nostdin', *inputs, '-filter_complex', ';'.join(filters),
                 '-map', f'[t{len(clips)-1}]', raw], log, 75)
        origin = {'engine': 'FFmpeg crossfade mix', 'model': '', 'source': 'authorized audio'}
    else:
        if sources and 'demucs' in request.casefold():
            sources = [separate(root, sources[0], job)]
            receipt['stem_engine'] = 'Demucs htdemucs CPU'
        raw, origin = _ace(job, creative_direction or request, bpm, seconds, sources, seed, prior=prior)
    mode = origin['engine']
    output = job / 'master.wav'
    execute(['ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', raw,
             '-t', str(seconds), '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '44100', '-ac', '2',
             '-c:a', 'pcm_s24le', output], log, 60)
    receipt['audio_engine'] = mode
    write(job / 'music-provenance.json', {**origin, 'genres': genres, 'decades': decades, 'bpm_requested': bpm,
                                        'seconds_requested': seconds, 'seed': seed, 'rights': evidence,
                                        'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest()})
    return output


def separate(root, source, job):
    deps = root / 'var' / 'music-deps'
    python = deps / 'demucs' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    weights = deps / 'demucs-models' / '955717e8-8726e21a.th'
    if not python.is_file() or not weights.is_file():
        raise ValueError('Install Demucs and the pinned local htdemucs checkpoint before requesting stems.')
    with weights.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != '8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4':
            raise ValueError('The Demucs weights fail the pinned SHA-256 check.')
    normalized = job / 'demucs-input.wav'
    log = job / 'music.log'
    execute(['ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', source,
             '-t', '60', '-ar', '44100', '-ac', '2', normalized], log, 45)
    stems = job / 'stems'
    execute([python, '-m', 'demucs', '--repo', deps / 'demucs-models', '-n', '955717e8',
             '--device', 'cpu', '--two-stems', 'vocals', '-o', stems, normalized], log, 180)
    result = stems / '955717e8' / normalized.stem / 'no_vocals.wav'
    if not result.is_file():
        raise ValueError('Demucs did not create the expected accompaniment stem.')
    return result


def cover(track, job, request):
    return produce(job / 'images', {'name': 'Original Studio Preview', 'category': 'instrumental music',
                                    'services': [request[:110]]}, consumer='music', design='album editorial')


def verify(root, track, job):
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(track)],
                            capture_output=True, check=True, timeout=25)
    report = json.loads(result.stdout)
    stream = report['streams'][0]
    duration = float(report['format']['duration'])
    if stream['codec_name'] != 'pcm_s24le' or stream['channels'] != 2 or not 9 <= duration <= 61:
        raise ValueError('Music QA requires audible stereo PCM for a 10–60 second preview.')
    stats = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-i', str(track), '-af', 'volumedetect',
                            '-f', 'null', '-'], capture_output=True, check=True, text=True, timeout=45).stderr
    peak = re.search(r'max_volume: (-?[\d.]+) dB', stats)
    if not peak or not -30 < float(peak.group(1)) <= -.1:
        raise ValueError('Music QA detected clipping or an inaudible output.')
    result = {'duration_seconds': duration, 'peak_dbfs': float(peak.group(1)), 'manual_review_required': True}
    from . import music_analysis
    media_python = root / 'var' / 'music-deps' / 'demucs' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if media_python.is_file():
        analysis = subprocess.run([str(media_python), str(Path(music_analysis.__file__)), str(track)],
                                  capture_output=True, timeout=100, check=False)
        if analysis.returncode:
            raise ValueError('Local Librosa analysis failed. Verify the Python audio dependency installation.')
        result.update(json.loads(analysis.stdout))
    else:
        try:
            result.update(music_analysis.analyse(track))
        except ImportError:
            result['beat_analysis'] = 'Librosa is not installed in the local JARVIS environment.'
    provenance = track.with_name('music-provenance.json')
    if provenance.is_file() and 'bpm' in result:
        target = read(provenance)['bpm_requested']
        result['bpm_requested'] = target
        result['tempo_review'] = abs(result['bpm'] - target) > target * .08
    return write(job / 'master-qa.json', result)
