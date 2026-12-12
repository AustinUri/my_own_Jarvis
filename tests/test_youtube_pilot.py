import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core.capabilities.router import workstation_workflow
from core.capabilities.workflows import runtime_plan
from core.capabilities.youtube_autopilot import pilot


class YouTubePilotTests(unittest.TestCase):
    def test_explicit_workstation_route_is_local_and_profiles_are_distinct(self):
        self.assertEqual(workstation_workflow(pilot.REQUEST), 'youtube-pilot')
        self.assertEqual(workstation_workflow(pilot.REQUEST + ' about sorting JSON keys'), 'youtube-pilot')
        self.assertIsNone(workstation_workflow('Upload the YouTube Factory pilot'))
        steps = runtime_plan('youtube-pilot', pilot.REQUEST)
        self.assertEqual([step.name for step in steps], ['script', 'narration', 'captions', 'render', 'verify'])
        profiles = pilot.reel.read(pilot.PROFILES)['channels']
        self.assertEqual(len(profiles), 5)
        self.assertEqual(len({profile['name'] for profile in profiles.values()}), 5)
        self.assertTrue(profiles['nori-blink']['made_for_kids'])
        self.assertTrue(profiles['little-explorers']['made_for_kids'])

    def test_script_uses_model_copy_and_verified_executable_output(self):
        def generate(_prompt, validate, *_args, **_kwargs):
            return validate({'title': 'Readable JSON', 'description': 'A local formatting demonstration.',
                             'scenes': [{'heading': f'Tutorial step {index}', 'narration': 'This is a valid short spoken line.'}
                                        for index in range(4)]})

        with TemporaryDirectory() as work, patch.object(pilot, 'structured', side_effect=generate):
            job = Path(work)
            script = pilot.reel.read(pilot.script(job, {}))
            evidence = pilot.reel.read(job / 'example-proof.json')
            self.assertEqual(script['scenes'][2]['code'], evidence['stdout'])
            self.assertEqual(evidence['exit_code'], 0)
            self.assertEqual(json.loads(evidence['stdout']), json.loads(evidence['input']))
            self.assertEqual(script['scenes'][0]['heading'], 'Tutorial step 0')
            sorted_script = pilot.reel.read(pilot.script(job, {}, sort_keys=True))
            sorted_example = pilot.reel.read(job / 'example-proof.json')
            self.assertIn('--sort-keys', sorted_script['scenes'][1]['code'])
            self.assertEqual(list(json.loads(sorted_example['stdout'])), ['alpaca', 'moose', 'zebra'])
            self.assertEqual(json.loads(sorted_example['stdout']), json.loads(sorted_example['input']))

    def test_caption_copy_uses_script_only_when_whisper_confirms_the_scene(self):
        with TemporaryDirectory() as work:
            job = Path(work)
            narration = job / 'narration.wav'
            script = pilot.reel.write(job / 'script.json', {'scenes': [
                {'heading': 'Input', 'narration': 'See the JSON data.'},
            ]})
            pilot.reel.write(job / 'narration-timeline.json', [{'start': 100, 'end': 1800}])
            transcript = pilot.reel.write(job / 'captions.json', [
                {'text': 'See the json data', 'startMs': 80, 'endMs': 1680},
            ])
            context = {'script': script, 'narration': narration}
            with patch.object(pilot.reel, 'captions', return_value=transcript):
                cue, = pilot.reel.read(pilot.captions(job, job, context, {}))
                self.assertEqual((cue['text'], cue['startMs'], cue['endMs']), ('See the JSON data.', 100, 1680))
                pilot.reel.write(transcript, [{'text': 'Unrelated audio', 'startMs': 80, 'endMs': 1680}])
                with self.assertRaisesRegex(ValueError, 'Whisper did not confirm'):
                    pilot.captions(job, job, context, {})
