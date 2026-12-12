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
            self.assertEqual(pilot.reel.json.loads(evidence['stdout']), pilot.reel.json.loads(evidence['input']))
            self.assertEqual(script['scenes'][0]['heading'], 'Tutorial step 0')
