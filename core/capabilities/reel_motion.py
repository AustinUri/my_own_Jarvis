"""Ground production Reels in footage, source actions and measurable motion."""

import hashlib
import json
import re
import subprocess
import wave

import numpy as np

from .media_assets import authorized
from .reel_factory import execute, read, write


FORMATS = {'.mp4': 'mov', '.mov': 'mov', '.webm': 'matroska', '.mkv': 'matroska'}
SIZE = (1080, 1920)


def _input(path):
    return ['-protocol_whitelist', 'file,pipe', '-f', FORMATS[path.suffix.lower()], '-i', path]


def _digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _duration(path):
    command = ['ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe', '-f', FORMATS[path.suffix.lower()],
               '-select_streams', 'v:0', '-show_entries', 'stream=codec_type,duration:format=duration', '-of', 'json', path]
    data = json.loads(subprocess.run(command, capture_output=True, timeout=18, check=True).stdout)
    if not data.get('streams'):
        raise ValueError('A production source needs a decodable video stream.')
    length = float(data['streams'][0].get('duration', 'nan'))
    return length if np.isfinite(length) else float(data['format']['duration'])


def _episode(root, ident):
    from .orchestration import _run_dir, artifact
    from .youtube_autopilot.creative_factory import story_digest

    trace = read(_run_dir(root, ident) / 'trace.json')
    if trace['workflow'] != 'video-factory' or trace['status'] != 'passed':
        raise ValueError('A reference run must be a passed original Video Factory episode with a scene timeline.')
    path = artifact(root, ident, 'output')
    story_step = next((step for step in trace['steps'] if step['name'] == 'story'), {})
    story_path = root / story_step.get('output', '')
    if (story_path.resolve() != story_path or not story_path.is_relative_to(root / 'var/youtube_autopilot/creative_drafts')
            or not story_path.is_file()):
        raise ValueError('The source episode has no verified storyboard.')
    story = read(story_path)
    report = read(path.with_suffix('.review.json'))
    if report['story_id'] != story['id'] or len(report['timeline']) != len(story['scenes']):
        raise ValueError('The render receipt does not match the source storyboard.')
    if report.get('story_digest') != story_digest(story):
        raise ValueError('The source storyboard no longer matches the rendered episode.')
    source = {'path': path.relative_to(root).as_posix(), 'sha256': _digest(path), 'scope': ['analyze', 'edit', 'export'],
              'credit': 'JARVIS original animation', 'evidence': f'Video Factory run {ident}'}
    fps = report['fps']
    shots = [{'path': source['path'], 'start': time['start_frame'] / fps,
              'end': (time['start_frame'] + time['frame_count']) / fps, 'action': scene['action'],
              'description': scene['caption'], 'narration': time['narration']}
             for scene, time in zip(story['scenes'], report['timeline'])]
    return story['title'], [source], shots


def _project(root, slug):
    edit = authorized(root, slug, scope='edit')
    analysis = authorized(root, slug, scope='analyze')
    paths = {item['path']: item for item in edit if item in analysis}
    folder = root / 'var/media-inbox' / slug
    cue_path = folder / 'reel-scenes.json'
    if cue_path.resolve() != cue_path or not cue_path.is_file() or cue_path.stat().st_size > 32_000:
        raise ValueError('Add reel-scenes.json with reviewed footage intervals and spoken lines to the media project.')
    data = read(cue_path)
    title, scenes = data.get('title'), data.get('scenes', [])
    if not isinstance(title, str) or not (3 <= len(title.strip()) <= 75) or not isinstance(scenes, list):
        raise ValueError('Provide a short title and a scenes list.')
    rows = []
    for row in scenes:
        if not isinstance(row, dict) or not isinstance(row.get('file'), str):
            raise ValueError('Every scene needs a local filename.')
        path = folder / row['file']
        relative = path.relative_to(root).as_posix() if path.is_relative_to(root) else ''
        if relative not in paths or path.suffix.lower() not in FORMATS:
            raise ValueError('Every scene must point to a rights-checked video file with analyze and edit scope.')
        if not all(isinstance(row.get(k), str) and 2 <= len(row[k]) <= limit and '\n' not in row[k]
                   for k, limit in (('action', 48), ('description', 125), ('narration', 145))):
            raise ValueError('Each scene needs a concise approved action, description and narration matching the frames.')
        if not all(type(row.get(key)) in (int, float) and np.isfinite(row[key]) for key in ('start', 'end')):
            raise ValueError('Each scene needs finite source start and end seconds.')
        rows.append(dict(row, path=relative))
    return title.strip(), list(paths.values()), rows


def source(root, job, request):
    from .video_style import RUN

    ident = re.search(r'\breference run (' + RUN + r')\b', request, re.I)
    project = re.search(r'\bmedia project ([a-z0-9-]+)\b', request, re.I)
    if bool(ident) == bool(project):
        raise ValueError('Production Reel needs one original Video Factory reference run or authorized media project. '
                         'For still-image concepts request an illustrated draft.')
    title, rights, scenes = _episode(root, ident[1].lower()) if ident else _project(root, project[1].lower())
    if not 5 <= len(scenes) <= 16:
        raise ValueError('Provide 5 to 16 reviewed action intervals for a production Reel.')
    durations = {key: _duration(root / key) for key in {scene['path'] for scene in scenes}}
    used = []
    for scene in scenes:
        start, end, file = scene['start'], scene['end'], scene['path']
        if not 0 <= start <= end - 1.0 or end - start > 9 or end > durations[file] + .065:
            raise ValueError('Use valid shot boundaries of 1 to 9 seconds inside the source video.')
        if any(file == other['path'] and start < other['end'] - .04 and other['start'] < end - .04 for other in used):
            raise ValueError('Production Reel source intervals may not overlap.')
        used.append(scene)
    paths = set(durations)
    return write(job / 'footage.json', {'title': title, 'rights': [row for row in rights if row['path'] in paths],
                 'niche': 'anime' if ident else None, 'scenes': scenes})


def style(root, job, request, footage):
    from . import video_style

    record = footage['rights'][0]
    profile = video_style.analyze(root, job, request, reference=(root / record['path'], record))
    if video_style.STYLE.search(request):
        return video_style.use(root, job, request)
    return write(job / 'applied-style.json', {'id': job.name, **read(profile)['parameters']})


def plan(job, footage, trend, style):
    scenes = footage['scenes']
    selected = trend.get('selected_opportunity') or {}
    # Start in the middle of a visible action and then establish context in chronological order.
    priority = ('hop', 'catch', 'jump', 'reveal', 'discover')
    candidates = [(i, word) for word in priority for i, scene in enumerate(scenes[:-1])
                  if word in scene['action'].casefold().split()]
    topic = (selected.get('topic') or '').casefold()
    relevant = [i for i, _ in candidates if topic and topic in scenes[i]['description'].casefold()]
    hook = relevant[0] if relevant else candidates[0][0] if candidates else 0
    limit = 6 if style['shot_seconds'] <= 4.0 else 5
    order = [hook, *[i for i in range(hook)][:2], *[i for i in range(hook + 1, len(scenes)-1)]]
    for index in range(len(scenes)-1):
        if index not in order:
            order.append(index)
    order = [*order[:limit - 1], len(scenes)-1]
    return write(job / 'script.json', {'title': footage['title'], 'production': True, 'scenes': [
        {**scenes[i], 'heading': scenes[i]['description'], 'source_index': i} for i in order],
        'hook': {'source_index': hook, 'strategy': 'visible action cold open'}, 'style_profile': style['id'],
        'audience': selected.get('audience'), 'trend_basis': selected.get('basis'),
        'trend_topic': selected.get('topic')})


def _sample_motion(path, start, duration, *, rendered=False):
    import cv2

    # Estimate camera translation/rotation/scale before measuring residual subject motion.
    crop = 'crop=iw:ih*0.64:0:ih*0.13,' if rendered else ''
    command = ['ffmpeg', '-v', 'error', '-nostdin', '-ss', str(start), *_input(path), '-t', str(duration),
               '-an', '-vf', f'fps=8,{crop}scale=112:192,format=gray', '-f', 'rawvideo', '-threads', '1', '-']
    raw = subprocess.run([str(x) for x in command], capture_output=True, timeout=25, check=True).stdout
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 192, 112)
    changed = []
    for previous, current in zip(frames, frames[1:]):
        points = cv2.goodFeaturesToTrack(previous, 80, .01, 5)
        aligned = previous
        if points is not None and len(points) >= 8:
            moved, status, _ = cv2.calcOpticalFlowPyrLK(previous, current, points, None)
            if status is not None and np.count_nonzero(status) >= 8:
                mask = status.ravel().astype(bool)
                transform, _ = cv2.estimateAffinePartial2D(points[mask], moved[mask])
                if transform is not None:
                    aligned = cv2.warpAffine(previous, transform, (112, 192), borderMode=cv2.BORDER_REFLECT)
        delta = current[12:-12, 10:-10].astype(float) - aligned[12:-12, 10:-10]
        changed.append(float(np.mean(np.abs(delta - np.median(delta)) >= 17)))
    ratio = float(np.mean(np.array(changed) >= .009)) if changed else 0
    return {'pairs': len(changed), 'motion_pair_ratio': round(ratio, 3),
            'median_changed_area': round(float(np.median(changed)), 4) if changed else 0}


def check_shot(motion, description):
    if motion['pairs'] < 5 or motion['motion_pair_ratio'] < .34:
        raise ValueError(f'Slideshow gate rejected weak subject motion in “{description}”. Use moving footage of that action.')


def build_shots(root, job, public, data, manifest, timeline):
    rights = {row['path']: row for row in manifest['rights']}
    for relative, receipt in rights.items():
        file = root / relative
        if file.resolve() != file or not file.is_relative_to(root) or _digest(file) != receipt['sha256']:
            raise ValueError('A rights-checked Reel source changed after intake.')
    clips, checks = [], []
    log = job / 'reel-footage.log'
    for i, (scene, stamp) in enumerate(zip(data['scenes'], timeline, strict=True)):
        source_index = scene['source_index']
        approved = manifest['scenes'][source_index]
        if any(scene[key] != approved[key] for key in ('path', 'start', 'end', 'action', 'description', 'narration')):
            raise ValueError('The planned visual or spoken action differs from its approved source interval.')
        source = root / scene['path']
        length = (stamp['end'] - stamp['start']) / 1000
        from_length = min(scene['end'] - scene['start'], length * 1.14)
        start = scene['start'] + max(0, ((scene['end'] - scene['start']) - from_length) * .19)
        motion = _sample_motion(source, start, from_length)
        check_shot(motion, scene['description'])
        name = f'action-{i + 1}.mp4'
        speed = length / from_length
        crop = 'crop=iw:trunc(ih*.86/2)*2:0:0,' if manifest.get('niche') == 'anime' else ''
        vf = (f'trim=duration={from_length:.6f},setpts={speed:.6f}*(PTS-STARTPTS),fps=30,{crop}scale=1080:1920:force_original_aspect_ratio=increase,'
              'crop=1080:1920,setsar=1,tpad=stop_duration=0.15:stop_mode=clone')
        execute(['ffmpeg', '-v', 'error', '-nostdin', '-ss', str(start), *_input(source), '-an', '-vf', vf,
                 '-t', str(length + .05), '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '3',
                 '-pix_fmt', 'yuv420p', public / name], log, 45)
        clips.append({**stamp, 'video': name, 'heading': scene['description']})
        checks.append({'source': scene['path'], 'source_index': scene['source_index'], 'approved_action': scene['action'],
                       'approved_narration': scene['narration'], 'start': start, 'source_seconds': from_length,
                       'motion': motion, 'match_basis': 'same approved storyboard or owner-reviewed action interval'})
    write(job / 'scene-validation.json', {'shots': checks, 'semantic_review': 'approved cues; no independent vision classification'})
    return clips


def sound_cues(path, timeline):
    sr = 24000
    result = np.zeros(round(timeline[-1]['end'] * sr / 1000) + sr // 4)
    for index, shot in enumerate(timeline):
        start = round(shot['start'] * sr / 1000)
        t = np.arange(round(.15 * sr)) / sr
        frequency = 392 if index == 0 else 659 if index == len(timeline)-1 else 262
        hit = .12 * np.sin(2*np.pi*frequency*t) * np.minimum(1, t*210) * np.exp(-29*t)
        result[start:start+len(t)] += hit
    with wave.open(str(path), 'wb') as out:
        out.setparams((1, 2, sr, 0, 'NONE', 'not compressed'))
        out.writeframes((result * 32767).astype('<i2').tobytes())


def audit(video, job, props):
    shots = props['scenes']
    if len(shots) < 5 or any('video' not in shot for shot in shots) or not props.get('words'):
        raise ValueError('Production requires five validated moving shots and timed word captions.')
    observed = []
    for shot in shots:
        duration = (shot['end'] - shot['start']) / 1000
        stats = _sample_motion(video, shot['start'] / 1000 + .12, duration - .25, rendered=True)
        check_shot(stats, shot['heading'])
        observed.append(stats)
    cut_deltas = []
    for shot in shots[1:]:
        frames = []
        for stamp in (shot['start']/1000 - .16, shot['start']/1000 + .18):
            command = ['ffmpeg', '-v', 'error', '-nostdin', '-ss', str(stamp), *_input(video), '-frames:v', '1',
                       '-vf', 'crop=iw:ih*.55:0:ih*.15,scale=64:64,format=gray', '-f', 'rawvideo', '-threads', '1', '-']
            raw = subprocess.run([str(x) for x in command], capture_output=True, timeout=12, check=True).stdout
            if len(raw) != 4096:
                raise ValueError('A production cut could not be independently decoded.')
            frames.append(np.frombuffer(raw, dtype=np.uint8).astype(float))
        cut_deltas.append(round(float(np.mean(np.abs(frames[0]-frames[1])) / 255), 4))
    cuts = sum(delta >= .037 for delta in cut_deltas)
    if cuts < 4:
        raise ValueError('Production QA detected fewer than four visible shot changes.')
    return {'validated_scene_count': len(shots), 'planned_cuts': len(shots) - 1, 'rendered_subject_motion': observed,
            'visible_cut_count': cuts, 'cut_visual_deltas': cut_deltas,
            'word_count': len(props['words']), 'scene_validation': 'scene-validation.json'}
