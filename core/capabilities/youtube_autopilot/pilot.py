"""Build the reviewed software pilot with the existing local Media Factory."""

from difflib import SequenceMatcher
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .. import reel_factory as reel
from ..workflow_inputs import structured


REQUEST = 'create an offline youtube factory pilot for ai tech academy'
CHANNEL = 'ai-tech-academy'
PROFILES = Path(__file__).with_name('channel_profiles.json')
SOURCE = 'https://docs.python.org/3/library/json.html#command-line-interface'
INPUT = '{"task":"render","checks":["audio","captions"],"ready":true}'


def script(job, receipt, *, sort_keys=False):
    command = [sys.executable, '-I', '-m', 'json.tool']
    input_text = '{"zebra":3,"alpaca":1,"moose":2}' if sort_keys else INPUT
    options = ['--sort-keys'] if sort_keys else []
    display_command = ' '.join(['python', '-m', 'json.tool', *options])
    completed = subprocess.run([*command, *options], input=input_text, capture_output=True,
                               encoding='utf-8', timeout=10, check=True)
    output = completed.stdout.strip()
    reel.write(job / 'example-proof.json', {'source': SOURCE, 'command': display_command,
                                            'input': input_text, 'stdout': output, 'exit_code': completed.returncode})

    def validate(data):
        def line(value, maximum):
            return isinstance(value, str) and 5 <= len(value) <= maximum and value.isprintable() and '://' not in value

        if (set(data) != {'title', 'description', 'scenes'} or not line(data['title'], 42)
                or not line(data['description'], 200) or len(data['scenes']) != 4):
            raise ValueError('Use a short title, one description and exactly four scenes.')
        for scene in data['scenes']:
            if (set(scene) != {'heading', 'narration'} or not line(scene['heading'], 35)
                    or not line(scene['narration'], 110) or not 6 <= len(scene['narration'].split()) <= 17):
                raise ValueError('Each scene needs a heading and a narration of 6 to 17 words.')
        if re.search(r'\b(?:minus|dot|dash|json.tool)\b', data['scenes'][1]['narration'], re.I):
            raise ValueError('Explain the purpose of the visible command without spelling it aloud.')
        if len({scene['heading'].casefold() for scene in data['scenes']}) != 4:
            raise ValueError('Give the four beats distinct headings.')
        return data

    demonstration = (
        'The verified demonstration runs python -m json.tool --sort-keys input.json. '
        'It prints the same keys in alphabetical order, with their original values, without changing the file. '
        'The on-screen example uses three animal names as keys: show their original order, then the sorted order. '
        if sort_keys else
        'The verified demonstration runs python -m json.tool input.json and prints the JSON with '
        'indentation. The sample data contains a task, a list of checks and a boolean. '
    )
    data = structured(
        'Write an original private English tutorial short for adult Python beginners. '
        'Return JSON with title (max 42), description (max 200), scenes (four distinct headings max 35 '
        'and narration max 110 characters, 6 to 17 words each). Sequence: show the raw input; '
        'show the command; show indented output; note the original file is unmodified. '
        + demonstration +
        'Explain what the visible command does without spelling it aloud. Use ordinary spoken words '
        'while the exact command and data are shown on screen. '
        'Only explain these verified facts. No links, promotions, claims about speed or extra commands.',
        validate, receipt, job, 'youtube-tutorial', tokens=430, timeout=100,
    )
    for scene, label, code in zip(data['scenes'], ('Input', 'Command', 'Output', 'Local file'),
                                  (input_text, display_command + ' input.json', output,
                                   'input.json  →  formatted output'), strict=True):
        scene.update(label=label, code=code)
    return reel.write(job / 'script.json', data)


def captions(root, job, context, receipt):
    narration = context['narration']
    observed = reel.read(reel.captions(root, narration, job, receipt))
    timeline = reel.read(narration.with_name('narration-timeline.json'))
    scenes = reel.read(context['script'])['scenes']
    cues = []
    for scene, span in zip(scenes, timeline, strict=True):
        matched = [item for item in observed if span['start'] <= (item['startMs'] + item['endMs']) / 2 < span['end']]
        words = ' '.join(item['text'] for item in matched)
        score = SequenceMatcher(None, _normalize(scene['narration']), _normalize(words)).ratio()
        if not matched or score < .85:
            raise ValueError(f'Whisper did not confirm the line for “{scene["heading"]}”. Review the narration.')
        cues.append({'text': scene['narration'], 'startMs': max(span['start'], matched[0]['startMs']),
                     'endMs': min(span['end'], matched[-1]['endMs']), 'whisper_similarity': round(score, 3)})
    return reel.write(job / 'tutorial-captions.json', cues)


def _normalize(text):
    return re.sub(r'\W+', '', text.casefold())


def render(root, job, context):
    deps = root / 'var' / 'reel-deps'
    if not (deps / 'node_modules' / '@remotion' / 'renderer' / 'package.json').is_file():
        raise ValueError('The offline tutorial requires the existing local Reel Factory dependencies.')
    data = reel.read(context['script'])
    timeline = reel.read(context['narration'].with_name('narration-timeline.json'))
    captions = reel.read(context['captions'])
    public = job / 'tutorial-media'
    public.mkdir()
    shutil.copyfile(context['narration'], public / 'voice.wav')
    props = reel.write(job / 'reel-props.json', {
        'tutorial': True, 'title': data['title'],
        'scenes': [{**scene, **timing} for scene, timing in zip(data['scenes'], timeline, strict=True)],
        'durationMs': timeline[-1]['end'], 'audio': 'voice.wav', 'captions': captions,
    })
    output = job / 'youtube-pilot.mp4'
    reel.execute(['node', reel.RENDERER / 'render.cjs', deps, public, props, output], job / 'render.log', 240)
    return output


def review(job, context):
    proof = reel.read(reel.verify(context['render'], job))
    captions = reel.read(context['captions'])
    if [cue['text'] for cue in captions] != [scene['narration'] for scene in reel.read(context['script'])['scenes']]:
        raise ValueError('Caption text differs from the verified script.')
    reel.execute(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-ss', '1',
                  '-i', context['render'], '-frames:v', '1', '-update', '1', job / 'thumbnail.png'],
                 job / 'thumbnail.log', 20)
    profiles = reel.read(PROFILES)
    return reel.write(job / 'youtube-review.json', {
        'channel': CHANNEL, 'profile_version': profiles['version'], 'format': 'short',
        'state': 'pending_independent_creative_review', 'made_for_kids_proposed': profiles['channels'][CHANNEL]['made_for_kids'],
        'disclosure_review': 'Label synthetic narration in the internal handoff. Owner must review platform disclosures.',
        'license_review': 'Project-authored layout and example. Verify the installed Piper voice and local renderer terms before release.',
        'technical_checks': proof, 'caption_min_scene_similarity': min(cue['whisper_similarity'] for cue in captions),
        'source': SOURCE,
        'owner_approved': False, 'external_calls_enabled': False, 'publishing_enabled': False,
        'audience_metrics': None, 'incremental_paid_provider_cost_ils': 0,
    })
