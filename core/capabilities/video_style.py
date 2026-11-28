"""Measure an authorized reference and extract reusable editing parameters."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from .media_assets import authorized
from .reel_factory import execute, read, whisper_tools, write


RUN = r'\d{8}-\d{6}-[a-f0-9]{8}'
STYLE = re.compile(r'\bstyle profile (' + RUN + r')\b', re.I)
LIMIT = 90


def _reference(root, request):
    from .orchestration import _run_dir, artifact

    project = re.search(r'\bmedia project ([a-z0-9-]+)\b', request, re.I)
    run = re.search(r'\breference run (' + RUN + r')\b', request, re.I)
    if bool(project) == bool(run):
        raise ValueError('Specify one reference run ID or one authorized media project for style analysis.')
    if project:
        rows = authorized(root, project[1].lower(), scope='analyze')
        videos = [row for row in rows if Path(row['path']).suffix.lower() in {'.mp4', '.mov', '.webm', '.mkv'}]
        if len(videos) != 1:
            raise ValueError('A style reference project needs exactly one authorized video file.')
        return root / videos[0]['path'], videos[0]

    job = _run_dir(root, run[1])
    trace = read(job / 'trace.json')
    workflow = trace['workflow']
    original = workflow in ('video-factory', 'reel')
    if workflow == 'anime-edit':
        sources = read(job / 'edit-sources.json')
        original = bool(sources) and all(row.get('credit') == 'JARVIS original'
                                        and (root / row['path']).resolve().is_relative_to(job) for row in sources)
    if not original or trace['status'] != 'passed':
        raise ValueError('Choose a successful original JARVIS video or supply a project with analysis rights.')
    path = artifact(root, run[1], 'output')
    return path, {'run': run[1], 'path': path.relative_to(root).as_posix(), 'credit': 'JARVIS original output'}


def _vision(path, cuts, cv2):
    capture = cv2.VideoCapture(str(path))
    motion, luminance, edge_density, colors, times = [], [], [], [], []
    previous = None
    index = 0
    try:
        while capture.grab():
            index += 1
            if (index - 1) % 4:
                continue
            ok, frame = capture.retrieve()
            if not ok:
                break
            stamp = (index - 1) / 24
            small = cv2.resize(frame, (96, 144), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            times.append(stamp)
            luminance.append(float(gray.mean()))
            edge_density.append(float(np.count_nonzero(cv2.Canny(gray, 55, 125)) / gray.size))
            colors.append(hsv[::12, ::12].reshape(-1, 3))
            if previous is not None and not any(stamp - .167 <= cut <= stamp for cut in cuts):
                flow = cv2.calcOpticalFlowFarneback(previous, gray, None, .5, 2, 11, 2, 5, 1.1, 0)
                motion.append((stamp, float(np.quantile(np.linalg.norm(flow, axis=2), .80))))
            previous = gray
    finally:
        capture.release()
    if len(times) < 2:
        raise ValueError('Style analysis needs more than one decoded video frame.')
    palette = np.concatenate(colors)
    chromatic = palette[(palette[:, 1] > 60) & (palette[:, 2] > 40)]
    counts = np.bincount(chromatic[:, 0] // 15, minlength=12)
    hues = [int(i * 30 + 15) for i in np.argsort(counts)[::-1][:3] if counts[i] > 0]
    flashes = [round(t, 3) for t, delta in zip(times[1:], np.diff(luminance))
               if abs(delta) >= 32 and not any(t - .167 <= cut <= t for cut in cuts)]
    return {'motion_p80': round(float(np.median([m for _, m in motion])), 3) if motion else None,
            'hook_motion_p80': round(float(np.median([m for t, m in motion if t <= 3])), 3)
            if any(t <= 3 for t, _ in motion) else None, 'edge_density': round(float(np.median(edge_density)), 3),
            'luma': round(float(np.median(luminance)), 1), 'saturation': round(float(np.mean(palette[:, 1]) / 255), 3),
            'dominant_hue_degrees': hues, 'brightness_jumps_seconds': flashes}


def _sound(audio, cuts, librosa):
    signal = np.frombuffer(audio, dtype='<f4')
    if len(signal) < 11025 or np.max(np.abs(signal)) < .001:
        return {'bpm': None, 'beats_seconds': [], 'onsets_seconds': [], 'cuts_near_beat_fraction': None}
    sr, hop = 22050, 256
    envelope = librosa.onset.onset_strength(y=signal, sr=sr, hop_length=hop)
    tempo, beats = librosa.beat.beat_track(onset_envelope=envelope, sr=sr, hop_length=hop, units='time', trim=False)
    onsets = librosa.onset.onset_detect(onset_envelope=envelope, sr=sr, hop_length=hop, units='time')
    return {'bpm': round(float(np.asarray(tempo).ravel()[0]), 1) if len(beats) >= 4 else None,
            'beats_seconds': np.round(beats, 3).tolist(), 'onsets_seconds': np.round(onsets, 3).tolist(),
            'cuts_near_beat_fraction': round(sum(np.min(abs(beats - cut)) <= .12 for cut in cuts) / len(cuts), 3)
            if cuts and len(beats) >= 4 else None}


def _spoken_hook(root, job, path, source):
    binary, model = whisper_tools(root)
    log = job / 'style-analysis.log'
    with TemporaryDirectory(dir=job) as work:
        audio, result = Path(work) / 'opening.wav', Path(work) / 'opening'
        execute(['ffmpeg', '-v', 'error', '-nostdin', *source, '-i', path, '-map', '0:a:0', '-t', '3',
                 '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', audio], log, 20)
        execute([binary, '--model', model, '--file', audio, '--no-gpu', '--threads', '4', '--language', 'auto',
                 '--no-prints', '--output-json', '--output-file', result], log, 55)
        lines = read(result.with_suffix('.json')).get('transcription', [])
    text = ' '.join(line['text'].strip() for line in lines if line.get('text')).strip()
    return {'transcript_excerpt': text[:400] or None, 'question_cue': '?' in text, 'review_required': True}


def analyze(root, job, request, *, reference=None):
    try:
        import cv2
        import librosa
        from scenedetect import ContentDetector, SceneManager, open_video
    except ImportError as exc:
        raise ValueError('Install the local Video Style Analyzer dependencies from requirements-video-style.txt.') from exc

    path, provenance = reference if reference else _reference(root, request)
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if provenance.get('sha256', digest) != digest:
        raise ValueError('Reference changed after the rights check.')
    demuxer = {'.mp4': 'mov', '.mov': 'mov', '.webm': 'matroska', '.mkv': 'matroska'}.get(path.suffix.lower())
    if not demuxer:
        raise ValueError('Choose an MP4, MOV, WebM or MKV reference.')
    source = ['-protocol_whitelist', 'file,pipe', '-f', demuxer]
    probe = ['ffprobe', '-v', 'error', *source, '-show_streams', '-show_format', '-of', 'json', path]
    meta = json.loads(subprocess.run(probe, capture_output=True, check=True, timeout=20).stdout)
    duration = float(meta['format'].get('duration') or 0)
    if not np.isfinite(duration) or duration < 1:
        raise ValueError('Choose a reference with at least one second of decodable video.')
    length = min(duration, LIMIT)
    command = ['ffmpeg', '-v', 'error', '-nostdin', *source, '-i', path, '-t', str(length)]
    with TemporaryDirectory(dir=job) as work:
        proxy = Path(work) / 'analysis.mp4'
        execute([*command, '-map', '0:v:0', '-vf', 'scale=384:384:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=24',
                 '-an', '-c:v', 'libx264', '-preset', 'ultrafast', '-threads', '2', proxy], job / 'style-analysis.log', 90)
        video = open_video(str(proxy))
        manager = SceneManager()
        manager.add_detector(ContentDetector(threshold=23, min_scene_len=8))
        manager.detect_scenes(video=video)
        cuts = [round(start.get_seconds(), 3) for start, _ in manager.get_scene_list() if 0 < start.get_seconds() < length]
        video.capture.release()
        visual = _vision(proxy, cuts, cv2)
    audio = b''
    if any(stream.get('codec_type') == 'audio' for stream in meta['streams']):
        audio = subprocess.run([*command, '-map', '0:a:0', '-ac', '1', '-ar', '22050', '-f', 'f32le', '-'],
                               capture_output=True, check=True, timeout=60).stdout
    sound = _sound(audio, cuts, librosa)
    lengths = np.diff([0, *cuts, length])
    hook = {'window_seconds': min(3, length), 'first_cut_seconds': cuts[0] if cuts else None,
            'cuts_in_opening': sum(t <= 3 for t in cuts), 'first_audio_onset': next(iter(sound['onsets_seconds']), None),
            'opening_motion_p80': visual['hook_motion_p80']}
    if 'with spoken hook' in request.casefold() and audio:
        hook['speech'] = _spoken_hook(root, job, path, source)
    params = {'shot_seconds': round(float(np.median(lengths)), 3), 'opening_seconds': cuts[0] if cuts else None,
              'motion': 'energetic' if (visual['motion_p80'] or 0) >= .30 else 'restrained',
              'tone': 'light' if visual['luma'] >= 128 else 'dark', 'saturation': visual['saturation'],
              'warm': bool(visual['dominant_hue_degrees'] and visual['dominant_hue_degrees'][0] < 90),
              'beat_sync': sound['cuts_near_beat_fraction'], 'bpm': sound['bpm']}
    return write(job / 'style-profile.json', {'version': 1, 'id': job.name,
                 'measured_at': datetime.now(timezone.utc).isoformat(), 'source': {**provenance, 'sha256': digest},
                 'coverage_seconds': round(length, 3), 'source_seconds': round(duration, 3),
                 'hook': hook, 'cuts_seconds': cuts, 'pacing': {'shot_lengths_seconds': np.round(lengths, 3).tolist(),
                 'cuts_per_minute': round(len(cuts) * 60 / length, 2)}, 'visual': visual, 'audio': sound, 'parameters': params,
                 'method_limits': ['Opening signals describe timing and motion. Hook meaning requires creative review.',
                                   'Brightness jumps are effect candidates. Effects and tempo may be ambiguous.']})


def use(root, job, request):
    from .orchestration import _run_dir, artifact

    match = STYLE.search(request)
    if not match:
        raise ValueError('Specify the complete Video Style Analyzer run ID after “style profile”.')
    ident = match[1].lower()
    trace = read(_run_dir(root, ident) / 'trace.json')
    if trace['workflow'] != 'video-style' or trace['status'] != 'passed':
        raise ValueError('Select a successful Video Style Analyzer run.')
    profile = read(artifact(root, ident, 'output'))
    if profile.get('version') != 1 or profile.get('id') != ident:
        raise ValueError('The profile is incompatible or does not match its analysis run.')
    params = profile.get('parameters', {})
    def in_range(key, low, high, optional=False):
        value = params.get(key)
        return (value is None and optional) or (type(value) in (int, float) and low <= value <= high)

    if (not in_range('shot_seconds', .01, LIMIT) or not in_range('opening_seconds', .01, LIMIT, True)
            or not in_range('saturation', 0, 1) or not in_range('bpm', 20, 500, True)
            or not in_range('beat_sync', 0, 1, True) or params.get('motion') not in ('energetic', 'restrained')
            or params.get('tone') not in ('light', 'dark') or type(params.get('warm')) is not bool):
        raise ValueError('The style profile has invalid editing parameters. Analyze the reference again.')
    return write(job / 'applied-style.json', {**params, 'id': ident})
