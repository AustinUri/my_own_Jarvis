import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core.capabilities.anime_edit import sources
from core.capabilities.media_assets import authorized
from core.capabilities.music_factory import _ace, _style
from core.capabilities.router import workstation_workflow
from core.capabilities.workflows import runtime_plan


class MediaFactoryTests(unittest.TestCase):
    def test_credit_without_edit_permission_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            project = root / 'var/media-inbox/garden'
            project.mkdir(parents=True)
            content = b'test input for the rights gate'
            asset = project / 'test.wav'
            asset.write_bytes(content)
            record = {'file': asset.name, 'sha256': hashlib.sha256(content).hexdigest(),
                      'credit': 'Test creator', 'evidence': 'Test owner confirmed rights', 'scope': ['edit']}
            manifest = project / 'rights.json'
            manifest.write_text(json.dumps({'assets': [record]}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'ownership or license'):
                authorized(root, 'garden')
            record['authorization'] = 'owned'
            manifest.write_text(json.dumps({'assets': [record]}), encoding='utf-8')
            self.assertEqual(authorized(root, 'garden')[0]['type'], 'audio')
            asset.write_bytes(b'different bytes')
            with self.assertRaisesRegex(ValueError, 'current bytes'):
                authorized(root, 'garden')
            with self.assertRaisesRegex(ValueError, 'ownership or license'):
                authorized(root, 'garden', scope='export')

    def test_franchise_request_requires_source_rights(self):
        with self.assertRaisesRegex(ValueError, 'authorized footage'):
            sources(Path('.'), Path('.'), 'Create an anime edit for Pokémon')

    def test_dispatch_and_bounded_series(self):
        request = 'Create a reel series about balcony basil | growing mint'
        plan = runtime_plan(workstation_workflow(request), request)
        self.assertEqual([step.name for step in plan], ['episode-1', 'episode-2', 'series'])
        self.assertEqual(plan[-1].needs, ('episode-1', 'episode-2'))
        self.assertEqual(workstation_workflow('Prepare a digital music product for run 20261128-161334-aecd8c35'),
                         'social-export')
        styles, decades, bpm = _style('Create 90s EDM and Phonk music at 142 bpm')
        self.assertEqual((styles, decades, bpm), (['phonk', 'edm'], ['90s'], 142))

    def test_ace_retry_checks_the_same_submitted_local_task(self):
        endpoint = 'http://127.0.0.1:8017'
        task = '550e8400-e29b-41d4-a716-446655440000'
        with tempfile.TemporaryDirectory() as folder:
            prior = Path(folder) / 'prior'
            prior.mkdir()
            (prior / 'ace-task.json').write_text(
                json.dumps({'endpoint': endpoint, 'task_id': task, 'status': 'pending'}), encoding='utf-8')
            result = {'data': [{'task_id': task, 'status': 1, 'result': json.dumps([
                {'file': '/v1/audio?path=fixture.wav', 'dit_model': 'acestep-v15-turbo'}])}]}
            with (
                patch.dict('os.environ', {'JARVIS_ACESTEP_URL': endpoint}),
                patch('core.capabilities.music_factory.hardware', return_value={'nvidia': [], 'ram_free_mib': 1}),
                patch('core.capabilities.music_factory._read',
                      side_effect=[json.dumps(result).encode(), b'fixture']) as transfer,
            ):
                artifact, metadata = _ace(Path(folder), 'Original music', 120, 12, [], 1, prior)
            self.assertEqual(artifact.read_bytes(), b'fixture')
            self.assertEqual(metadata['task_id'], task)
            self.assertEqual([call.args[0] for call in transfer.call_args_list],
                             [endpoint + '/query_result', endpoint + '/v1/audio?path=fixture.wav'])


if __name__ == '__main__':
    unittest.main()
