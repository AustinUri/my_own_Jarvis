"""Produce a short private vertical reel using local media adapters."""
from __future__ import annotations

import hashlib
import json
import os
from difflib import SequenceMatcher
from pathlib import Path
import re
import shutil
import subprocess
import wave

from .image_factory import produce
from .workflow_inputs import structured
from .youtube_autopilot import manager
from .youtube_autopilot.voice import _synthesize


RENDERER = Path(__file__).with_name('reel_renderer')


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    return path


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def execute(args, log, timeout):
    with log.open('a', encoding='utf-8') as stream:
        result = subprocess.run([str(a) for a in args], stdin=subprocess.DEVNULL, stdout=stream,
                                stderr=subprocess.STDOUT, timeout=timeout, check=False)
    if result.returncode:
        raise RuntimeError(f'{Path(args[0]).name} failed (exit {result.returncode}). See {log.name} in the run folder.')


def script(request, receipt, job, *, style=None):
    def validate(data):
        if not isinstance(data, dict) or set(data) != {'title', 'scenes'}:
            raise ValueError('Use title and scenes')
        if not isinstance(data['scenes'], list) or len(data['scenes']) != 3:
            raise ValueError('Write exactly three scenes')
        def short(value, limit):
            return (isinstance(value, str) and 2 <= len(value.strip()) <= limit
                    and re.search('[a-zA-Z]', value)
                    and '\n' not in value and '://' not in value)
        if not short(data['title'], 42):
            raise ValueError('Use a title of at most 42 characters')
        for scene in data['scenes']:
            if (not isinstance(scene, dict) or set(scene) != {'heading', 'narration', 'visual'}
                    or not short(scene['heading'], 45) or not short(scene['narration'], 125)
                    or not short(scene['visual'], 88)):
                raise ValueError('Each scene needs short heading, narration and visual strings')
        if len({scene['heading'].casefold() for scene in data['scenes']}) != 3:
            raise ValueError('Use three distinct headings')
        return data

    brief = re.sub(r'\b(?:with kokoro|diffusion visuals|style profile [\w-]+)\b', '', request, flags=re.I)
    direction = ('Start with a single short spoken hook and an image that shows the result immediately. '
                 'Keep one visual subject across the three beats, from wide to close to resolved. '
                 'Preserve any practical steps specified in the brief. ' if style else '')
    data = structured('Write a private original English reel. Three beats: hook, detail, payoff. '
                      'Return compact JSON only: title (max 42 characters), scenes (exactly three). '
                      'Each scene: heading (max 40 chars), narration (9 to 15 spoken words, max 110 chars), '
                      'visual (max 70 chars). Give calm, specific advice and avoid scolding hooks, guarantees or copyrighted character '
                      'imitation or URLs. ' + direction + 'Brief: '
                      + json.dumps(brief[:900], ensure_ascii=False), validate, receipt, job, 'reel-script',
                      tokens=300, timeout=100)
    return write(job / 'script.json', data)


def visuals(script_path, job, request, *, style=None):
    data = read(script_path)
    assets = []
    design = ('editorial' if not style else f"editorial documentary still, {style['tone']} values, "
              f"{'warm' if style['warm'] else 'cool'} accents, tactile detail, consistent art direction")
    for i, scene in enumerate(data['scenes']):
        folder = job / f'visual-{i+1}'
        assets.append(produce(folder, {'name': scene['heading'], 'category': scene['visual'],
                                       'services': [data['title']]}, consumer='reel', design=design, portrait=bool(style),
                              mode='diffusion' if 'diffusion visuals' in request.casefold() else 'illustration'))
    return write(job / 'visuals.json', [path.relative_to(job).as_posix() for path in assets])


def narration(root, job, script_path, request, receipt):
    use_kokoro = bool(re.search(r'\bwith kokoro\b', request, re.I))
    cfg = {} if use_kokoro else manager.config(manager.setup(root / 'var' / 'youtube_autopilot'))
    model = cfg.get('piper_model')
    binary = cfg.get('piper_bin') or 'piper'
    if not use_kokoro and (not model or not Path(model).is_file() or not shutil.which(binary)):
        raise ValueError('Configure a local Piper voice in Video Factory, or install Kokoro and request “with Kokoro”.')
    if use_kokoro:
        from .reel_kokoro import speaker
        speak = speaker(root)
        receipt['voice'] = 'Kokoro 82M ONNX, af_heart'
    else:
        speak = lambda text, path: _synthesize(text, model, binary, path)
        receipt['voice'] = Path(model).name
    result = job / 'narration.wav'
    timeline = []
    frames = 0
    with wave.open(str(result), 'wb') as track:
        track.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        for i, scene in enumerate(read(script_path)['scenes']):
            raw, normalized = job / f'voice-{i}.wav', job / f'voice-{i}-16k.wav'
            speak(scene['narration'], raw)
            execute(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-i', raw,
                     '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', normalized], job / 'narration.log', 25)
            with wave.open(str(normalized), 'rb') as part:
                count = part.getnframes()
                if not 10_000 <= count <= 200_000:
                    raise ValueError('A reel line produced empty speech or exceeded 12.5 seconds. Shorten the script.')
                track.writeframes(part.readframes(count))
            track.writeframes(b'\0' * 8000)
            end = frames + count + 4000
            timeline.append({'start': round(frames / 16), 'end': round(end / 16)})
            frames = end
    write(job / 'narration-timeline.json', timeline)
    return result


def whisper_tools(root):
    folder = root / 'third_party' / 'whisper.cpp'
    binary = shutil.which('whisper-cli') or str(folder / ('whisper-cli.exe' if os.name == 'nt' else 'whisper-cli'))
    model = folder / 'models/ggml-base.bin'
    if not model.is_file() or not shutil.which(binary):
        raise ValueError('Install local whisper.cpp and its GGML base model in third_party/whisper.cpp.')
    return binary, model


def align_words(items, scenes, timeline):
    """Keep measured word times and restore the approved script spelling by utterance."""
    output = []
    group = 0
    for scene, span in zip(scenes, timeline, strict=True):
        measured = [word for word in items if span['start'] <= (word['startMs'] + word['endMs']) / 2 < span['end']]
        approved = scene['narration'].split()
        left = re.sub(r'[^\w ]', '', ' '.join(approved).casefold())
        right = re.sub(r'[^\w ]', '', ' '.join(word['text'] for word in measured).casefold())
        if len(measured) != len(approved) or SequenceMatcher(None, left, right).ratio() < .78:
            raise ValueError(f'Whisper words do not align with the approved line for “{scene["heading"]}”. Review the audio.')
        held = 0
        for word, exact in zip(measured, approved, strict=True):
            output.append({**word, 'text': exact, 'group': group})
            held += 1
            if held == 3 or exact.endswith(('.', '?', '!')):
                held = 0
                group += 1
        if held:
            group += 1
    return output


def captions(root, audio, job, receipt, *, script_path=None):
    production = script_path is not None
    binary, model = whisper_tools(root)
    prefix = job / 'whisper'
    execute([binary, '--model', model, '--file', audio, '--language', 'en', '--threads', '4',
             '--no-gpu', '--max-len', '1' if production else '35', '--split-on-word', '--output-json', '--output-file', prefix],
            job / 'whisper.log', 110)
    with wave.open(str(audio), 'rb') as track:
        duration = round(1000 * track.getnframes() / track.getframerate())
    items = []
    for line in read(prefix.with_suffix('.json')).get('transcription', []):
        offsets = line['offsets']
        text = line['text'].strip()
        start, end = max(0, offsets['from']), min(duration, offsets['to'])
        if 0 <= start < end and 1 <= len(text) <= 94:
            items.append({'text': text, 'startMs': start, 'endMs': end, 'timestampMs': None, 'confidence': None})
    if not items or max(item['endMs'] for item in items) < duration / 2:
        raise ValueError('Whisper did not return useful captions. Review whisper.log and narration.wav.')
    if production and (len(items) < 12 or any(len(item['text'].split()) != 1 for item in items)):
        raise ValueError('Production captions need individually timed words from Whisper.')
    if production:
        items = align_words(items, read(script_path)['scenes'], read(audio.with_name('narration-timeline.json')))
    receipt['caption_count'] = len(items)
    return write(job / 'captions.json', items)


def render(root, job, context):
    deps = root / 'var' / 'reel-deps'
    if not (deps / 'node_modules' / '@remotion' / 'renderer' / 'package.json').is_file():
        raise ValueError('Install the pinned local Reel Factory dependencies before rendering. See TOOL_REGISTRY.md.')
    data = read(context['script'])
    production = bool(data.get('production'))
    public = job / 'reel-media'
    public.mkdir()
    timeline = read(context['narration'].with_name('narration-timeline.json'))
    style = read(context['style']) if 'style' in context else None
    shots = []
    if production:
        from .reel_motion import build_shots
        shots = build_shots(root, job, public, data, read(context['footage']), timeline)
    else:
        manifest = context['visuals']
    for i, relative in enumerate([] if production else read(manifest)):
        source = (manifest.parent / relative).resolve()
        if not source.is_relative_to(manifest.parent) or source.name != 'provenance.json':
            raise ValueError('An image provenance path escapes the reel run.')
        asset = source.with_name('image-960.webp')
        expected = next(item['sha256'] for item in read(source)['derivatives'] if item['file'] == asset.name)
        if hashlib.sha256(asset.read_bytes()).hexdigest() != expected:
            raise ValueError('A reel image differs from its Image Factory provenance.')
        name = f'shot-{i+1}.webp'
        shutil.copyfile(asset, public / name)
        shots.append({**timeline[i], 'image': name, 'position': ('50% 50%', '36% 50%', '64% 50%')[i],
                      'heading': data['scenes'][i]['heading']})
    shutil.copyfile(context['narration'], public / 'voice.wav')
    treatment = None
    if style:
        from .anime_edit import original_rhythm
        bpm = min(142, max(88, style['bpm'] or 108))
        original_rhythm(public / 'score.wav', bpm, timeline[-1]['end'] / 1000 + .1, dynamic=True)
        treatment = {'profile': style['id'], 'score': 'score.wav', 'bpm': bpm,
                     'cutawayMs': round(1000 * min(2.5, max(.85, style['shot_seconds']))),
                     'openingMs': round(1000 * min(1.6, max(.65, style['opening_seconds'] or 1.0))),
                     'zoom': .13 if style['motion'] == 'energetic' else .075,
                     'accent': '#ffc98b' if style['warm'] else '#b4ede1',
                     'saturation': round(min(1.25, max(.9, .83 + style['saturation']*.75)), 2)}
    if production:
        from .reel_motion import sound_cues
        sound_cues(public / 'cut-cues.wav', timeline)
    props = write(job / 'reel-props.json', {'title': data['title'], 'scenes': shots, 'durationMs': timeline[-1]['end'],
                                         'audio': 'voice.wav', 'captions': read(context['captions']), 'style': treatment,
                                         'production': production, 'words': read(context['captions']) if production else []})
    output = job / 'reel.mp4'
    execute(['node', RENDERER / 'render.cjs', deps, public, props, output], job / 'remotion-render.log', 360 if production else 220)
    return output


def verify(video, job):
    props_path = video.parent / 'reel-props.json'
    props = read(props_path) if props_path.is_file() else {}
    production = props.get('production') is True
    width, height = (1080, 1920) if production or props.get('tutorial') is True else (720, 1280)
    probe = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(video)],
                           capture_output=True, check=True, timeout=25)
    metadata = json.loads(probe.stdout)
    visual = next((stream for stream in metadata['streams'] if stream['codec_type'] == 'video'), {})
    audio = next((stream for stream in metadata['streams'] if stream['codec_type'] == 'audio'), {})
    duration = float(metadata['format']['duration'])
    if ((visual.get('width'), visual.get('height'), visual.get('codec_name')) != (width, height, 'h264')
            or audio.get('codec_name') != 'aac' or not 3 <= duration <= 39):
        raise ValueError(f'Reel QA requires {width} × {height} H.264 with AAC audio and a 3–39 second duration.')
    execute(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-xerror', '-i', video, '-f', 'null', '-'],
            job / 'reel-qa.log', 60)
    details = {}
    if production:
        from .reel_motion import audit
        details = audit(video, job, props)
    return write(job / 'reel-qa.json', {'duration_seconds': duration, 'width': width, 'height': height,
                                       'video': 'h264', 'audio': 'aac', 'manual_review_required': True,
                                       'production': production, **details})
