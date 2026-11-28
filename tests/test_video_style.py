import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from core.capabilities.router import workstation_workflow
from core.capabilities.video_style import _reference, _sound, use
from core.capabilities.workflows import runtime_plan


class VideoStyleTests(unittest.TestCase):
    def test_style_is_an_explicit_dependency_of_both_factories(self):
        suffix = ' using style profile 20261128-213115-530ae4c2'
        for request, family in (('Create an original edit', 'anime-edit'), ('Create an illustrated draft reel', 'reel')):
            self.assertEqual(workstation_workflow(request + suffix), family)
            self.assertEqual(runtime_plan(family, request + suffix)[0].adapter, 'style-use')
            render = next(stage for stage in runtime_plan(family, request + suffix) if stage.name == 'render')
            self.assertIn('style', render.needs)
            self.assertNotIn('style', [stage.name for stage in runtime_plan(family, request)])

    def test_unapproved_reference_and_missing_profile_fail_actionably(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            with self.assertRaisesRegex(ValueError, 'rights.json'):
                _reference(root, 'Analyze video style from media project unknown')
            project = root / 'var/media-inbox/unknown'
            project.mkdir(parents=True)
            (project / 'reference.mp4').write_bytes(b'reference')
            (project / 'rights.json').write_text(json.dumps({'assets': [{
                'file': 'reference.mp4', 'sha256': hashlib.sha256(b'reference').hexdigest(),
                'authorization': 'licensed', 'scope': ['edit'], 'credit': 'Creator', 'evidence': 'Edit license',
            }]}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'permitting analyze'):
                _reference(root, 'Analyze video style from media project unknown')
            with self.assertRaisesRegex(ValueError, 'run ID'):
                use(root, root, 'Create a reel using style profile invalid')

    def test_silent_reference_has_no_invented_bpm(self):
        self.assertEqual(_sound(b'\0' * 90000, [1.0], None)['beats_seconds'], [])
        self.assertIsNone(_sound(b'', [1.0], None)['bpm'])
