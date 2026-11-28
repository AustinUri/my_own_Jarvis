"""Rights-scoped local montage with audio-driven cut points."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import wave

import numpy as np

from .image_factory import produce
from .media_assets import authorized
from .reel_factory import execute, read, write, verify as verify_reel


def original_rhythm(output, bpm, seconds=12, mood='cinematic', *, dynamic=False):
    sr = 24000
    n = np.arange(sr * seconds)
    time = n / sr
    phase = time % (60 / bpm)
    kick = .52 * np.sin(2 * np.pi * (48 * phase + 3.2 * (1 - np.exp(-40 * phase)))) * np.exp(-15 * phase)
    offbeat = (time + 30 / bpm) % (60 / bpm)
    hats = .055 * np.sin(2 * np.pi * 5700 * time) * np.exp(-55 * offbeat)
    notes = (55, 65.4, 73.4, 49) if mood == 'phonk' else (73.4, 87.3, 98, 65.4)
    note = np.take(notes, (time * bpm / 240).astype(int) % len(notes))
    bass = .19 * np.sin(2 * np.pi * np.cumsum(note) / sr) * np.exp(-2.8 * phase)
    fade = np.minimum(1, np.minimum(time * 50, (seconds - time) * 6))
    mix = kick + hats + bass
    if dynamic:
        pulse = np.sin(2 * np.pi * np.cumsum(note * 4) / sr) * np.exp(-5.4 * offbeat)
        buildup = np.clip(time / max(1, seconds * .7), 0, 1)
        mix = kick * (.65 + .35 * buildup) + hats + bass + .065 * buildup * pulse
    pcm = (np.clip(mix * fade, -1, 1) * 32767).astype('<i2')
    with wave.open(str(output), 'wb') as audio:
        audio.setparams((1, 2, sr, 0, 'NONE', 'not compressed'))
        audio.writeframes(pcm.tobytes())


def sources(root, job, request, *, creative_direction='', style=None, receipt=None):
    project = re.search(r'\bmedia project ([a-z0-9-]+)\b', request, re.I)
    if project:
        rows = authorized(root, project.group(1).lower())
        if not any(row['type'] == 'visual' for row in rows) or sum(row['type'] == 'audio' for row in rows) != 1:
            raise ValueError('An edit needs visual footage and exactly one authorized soundtrack.')
    else:
        if re.search(r'pok[eé]mon|dragon ball|naruto', request, re.I):
            raise ValueError('Add authorized footage and soundtrack rights to a media project, or request an original anime edit.')
        if not re.search(r'\boriginal\b', request, re.I):
            raise ValueError('Specify a media project or request an original anime edit.')
        rows = []
        brief = creative_direction or request
        palette_seed = hashlib.sha256(brief.encode()).digest()[0]
        scenes = (
            ('Beyond the Ridge', 'moonlit mountain horizon and distant stars'),
            ('The Signal', 'copper light suspended over an ancient forest'),
            ('Last Light', 'bright sunrise behind a winding ridge'),
        )
        if style:
            from .workflow_inputs import structured

            def validate(data):
                shots = data['shots']
                if (not isinstance(shots, list) or len(shots) != 4
                        or any(not isinstance(x, str) or not 10 <= len(x) <= 110 or '://' in x for x in shots)
                        or len(set(shots)) != 4):
                    raise ValueError('Use four different image descriptions, each 10 to 110 characters.')
                return shots

            brief = re.sub(r'\bstyle profile [\w-]+\b|\bdiffusion visuals\b', '', brief, flags=re.I)
            cuts = structured('Design an original short montage as four shots: striking opening, revealing detail, '
                              'escalation and visual resolution. Stay on one subject/world with clear action. '
                              'Use varied framing. No text, brands or franchise characters. Return compact JSON '
                              'with one key shots, a list of four image descriptions of at most 95 characters each. '
                              'Subject: ' + json.dumps(brief[:480]), validate, receipt, job, 'edit-shot-plan',
                              tokens=245, timeout=95)
            scenes = tuple(zip(('Opening', 'Detail', 'Escalation', 'Resolution'), cuts))
            write(job / 'edit-shot-plan.json', {'subject': brief, 'shots': cuts, 'style_profile': style['id']})
        design = ('high contrast cinematic illustration' if not style else
                  f"cinematic film still, {style['tone']} values, {'warm' if style['warm'] else 'cool'} accents, layered depth")
        for i, (title, category) in enumerate(scenes):
            image = produce(job / f'shot-{i}', {'name': title, 'category': category, 'services': [brief[:160]]},
                            consumer='anime', design=design, portrait=bool(style),
                            mode='diffusion' if 'diffusion visuals' in request.casefold() else 'illustration')
            asset = image.with_name('image-960.webp')
            rows.append(_original(root, asset, 'visual', image.relative_to(root).as_posix()))
        rhythm = job / 'original-rhythm.wav'
        bpm = min(148, max(88, style['bpm'] or 121)) if style else 116 + palette_seed % 19
        original_rhythm(rhythm, bpm, dynamic=bool(style))
        rows.append(_original(root, rhythm, 'audio', 'JARVIS-generated percussion and bass'))
    return write(job / 'edit-sources.json', rows)


def _original(root, path, media_type, evidence):
    return {'path': path.relative_to(root).as_posix(), 'type': media_type,
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'credit': 'JARVIS original',
            'scope': ['edit', 'export'], 'evidence': evidence}


def edit(root, job, manifest, *, style=None):
    rows = read(manifest)
    assets = []
    for row in rows:
        path = root / row['path']
        if path.resolve() != path or not path.is_relative_to(root):
            raise ValueError('Edit source resolves outside the JARVIS workspace.')
        with path.open('rb') as source:
            if hashlib.file_digest(source, 'sha256').hexdigest() != row['sha256']:
                raise ValueError('An edit source changed after its rights and provenance check.')
        assets.append((row['type'], path))
    visuals = [path for kind, path in assets if kind == 'visual']
    soundtrack = next(path for kind, path in assets if kind == 'audio')
    audio = job / 'edit-beats.wav'
    log = job / 'anime-edit.log'
    execute(['ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', soundtrack, '-t', '18', '-ar', '24000',
             '-ac', '1', '-c:a', 'pcm_s16le', audio], log, 50)
    with wave.open(str(audio), 'rb') as track:
        samples = np.frombuffer(track.readframes(track.getnframes()), dtype='<i2').astype(float)
    duration = len(samples) / 24000
    if duration < 4:
        raise ValueError('Provide a soundtrack with at least four seconds of audible rhythm.')
    energy = np.mean(abs(samples[:len(samples)//480*480].reshape(-1, 480)), axis=1)
    novelty = np.maximum(0, np.diff(energy, prepend=energy[0]))
    cuts = [0.0]
    threshold = max(60, float(np.quantile(novelty, .91)))
    hold = min(2.5, max(.85, style['shot_seconds'])) if style else 1.15
    opening = min(1.45, max(.55, style['opening_seconds'] or hold)) if style else hold
    for i in range(1, len(novelty) - 1):
        time = i * .02
        if (novelty[i] >= threshold and novelty[i-1] <= novelty[i] > novelty[i+1]
                and time - cuts[-1] >= (opening if len(cuts) == 1 else hold)
                and duration-time >= (1.55 if style else 1)):
            cuts.append(time)
    if len(cuts) < 3:
        raise ValueError('No stable cut points were detected. Use an authorized soundtrack with clearer transients.')
    cuts.append(duration)
    segments = []
    for i, (start, end) in enumerate(zip(cuts, cuts[1:])):
        source = visuals[min(len(visuals)-1, i * len(visuals) // (len(cuts)-1)) if style else i % len(visuals)]
        frames = max(1, round(end * 30) - round(start * 30))
        out = job / f'cut-{i}.mp4'
        still = source.suffix.lower() in {'.png', '.jpg', '.webp'}
        args = ['-f', 'image2', '-loop', '1', '-framerate', '30'] if still else ['-stream_loop', '-1']
        saturation = min(1.2, max(.86, .82 + style['saturation']*.65)) if style else .91
        grade = f'contrast=1.12:saturation={saturation:.3f},vignette=angle=PI/7' if style else 'contrast=1.14:saturation=0.91,vignette=angle=PI/6'
        transform = ('scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,'
                     f'setsar=1,fps=30,eq={grade}')
        if still:
            travel = (.18 if style['motion'] == 'energetic' else .10) if style else .06
            zoom = '1+0.14*on/120'
            if style:
                zoom = f'1.02+{travel:.3f}*on/{frames}' if i % 2 == 0 else f'1.15-{travel/2:.3f}*on/{frames}'
            transform += f",zoompan=z='{zoom}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=720x1280:fps=30"
        execute(['ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', *args, '-i', source, '-an', '-vf', transform,
                 '-frames:v', str(frames), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-threads', '4',
                 '-preset', 'veryfast', out], log, 60)
        segments.append(out)
    concat = job / 'edit-concat.txt'
    concat.write_text(''.join(f"file '{p.name}'\n" for p in segments), encoding='utf-8')
    result = job / 'anime-edit.mp4'
    execute(['ffmpeg', '-v', 'error', '-nostdin', '-f', 'concat', '-safe', '1', '-i', concat, '-i', audio,
             '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-shortest',
             '-movflags', '+faststart', result], log, 45)
    write(job / 'edit-timeline.json', {'cut_seconds': cuts, 'method': 'measured onset peaks', 'sources': rows,
                                      'style_profile': style['id'] if style else None})
    return result


def verify(video, job):
    receipt = read(verify_reel(video, job))
    receipt['beat_cut_count'] = len(read(video.parent / 'edit-timeline.json')['cut_seconds']) - 2
    return write(job / 'anime-edit-qa.json', receipt)
