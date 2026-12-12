import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.capabilities.integration_lifecycle import activity, load_rows, source_intake


ROOT = Path(__file__).resolve().parents[1]


class IntegrationLifecycleTests(unittest.TestCase):
    def test_media_evaluation_pool_does_not_register_unexecuted_providers(self):
        pool = [row for row in load_rows(ROOT) if row.get('evaluation_pool') == 'media-factory']
        self.assertEqual({row['id'] for row in pool}, {
            'synvia-open-higgsfield', 'wide-trace-open-higgsfield', 'higgsfield-official-cli',
            'higgsfield-official-skills', 'higgsfield-distributed-training',
        })
        for row in pool:
            self.assertIn('reviewed', row['stages'])
            self.assertFalse({'registered', 'runtime-tested', 'verified'} & set(row['stages']))
            self.assertRegex(row['source'], r'/tree/[0-9a-f]{40}$')

    def test_handoff_intake_does_not_promote_opaque_sources(self):
        data = source_intake(ROOT)
        rows = data['sources']
        self.assertEqual(len({row['id'] for row in rows}), 115)
        self.assertEqual(len({row['url'] for row in rows if row['url']}), sum(bool(row['url']) for row in rows))
        self.assertEqual(data['requirements'], 19)
        posts = [row for row in rows if row.get('origin_type') == 'instagram-post'
                 or row['url'].startswith('https://www.instagram.com/p/')]
        self.assertEqual(len(posts), 72)
        self.assertTrue(all(row['access'] == 'blocked' and not row['evidence'] for row in posts))
        self.assertTrue(any(row.get('carousel_image_index') == 1 and '?' not in row['url'] for row in posts))
        humanizer = [row for row in rows if row['url'] == 'https://github.com/blader/humanizer']
        self.assertEqual(len(humanizer), 1)
        self.assertIn('humanizer', humanizer[0]['capabilities'])

    def test_every_harvest_family_is_reconciled_without_counting_it_as_verified(self):
        rows = {row['id']: row for row in load_rows(ROOT)}
        lock = json.loads((ROOT / 'skills/harvest-lock.json').read_text(encoding='utf-8'))
        self.assertTrue({row['id'] for row in lock['historical']['sources']} <= rows.keys())
        self.assertEqual(rows['diagram-design']['stages'], ['received'])
        self.assertEqual(rows['viral-scout']['kind'], 'concept')
        self.assertNotIn('verified', rows['viral-scout']['stages'])
        self.assertIn('rejected', rows['rejected-raindrops']['stages'])

    def test_only_locally_confirmed_passing_evidence_counts_and_uses_are_deduplicated(self):
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / 'skills').mkdir()
            for name in ('integration-lifecycle.json', 'harvest-lock.json'):
                (root / 'skills' / name).write_bytes((ROOT / 'skills' / name).read_bytes())
            trace = root / 'var/skill-runs/20261128-221040-3104c54a/trace.json'
            trace.parent.mkdir(parents=True)
            runtime = {'workflow': 'reel', 'id': trace.parent.name, 'status': 'failed', 'steps': [
                {'adapter': 'reel-render', 'status': 'passed', 'skills': [
                    {'id': 'reel-factory', 'mode': 'runtime'}, {'id': 'remotion/render', 'mode': 'instruction'},
                    {'id': 'remotion/captions', 'mode': 'instruction'}]},
                {'status': 'reused', 'skills': [{'id': 'viral-scout', 'mode': 'reviewed method reference'}]}]}
            trace.write_text(json.dumps(runtime), encoding='utf-8')
            mismatch = activity(root, [runtime])
            self.assertEqual(mismatch['verified_runtime'], 0)
            runtime['status'] = 'passed'
            output = trace.with_name('output.mp4')
            output.write_bytes(b'local evidence fixture')
            runtime['output'] = output.relative_to(root).as_posix()
            trace.write_text(json.dumps(runtime), encoding='utf-8')
            snapshot = activity(root, [runtime])
            rows = {row['id']: row for row in snapshot['rows']}
            self.assertEqual(snapshot['verified_runtime'], 2)
            self.assertEqual(rows['reel-factory']['usage']['runtime'], 1)
            self.assertEqual(rows['remotion']['usage']['instruction'], 1)
            self.assertEqual(rows['viral-scout']['usage']['method'], 0)
            self.assertTrue(rows['website-factory']['recorded_verified'])
            self.assertNotIn('verified', rows['website-factory']['stages'])
