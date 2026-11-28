from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.capabilities.reel_factory import align_words, read
from core.capabilities.reel_motion import check_shot, plan, source
from core.capabilities.router import workstation_workflow
from core.capabilities.workflows import runtime_plan


class ReelMotionTests(unittest.TestCase):
    def test_production_routes_automatic_radar_and_style(self):
        request = 'Repurpose reference run 20261128-210316-64f5e573 as a reel'
        self.assertEqual(workstation_workflow(request), 'reel')
        steps = runtime_plan('reel', request)
        self.assertEqual([step.name for step in steps[:4]], ['footage', 'trend-evidence', 'style', 'script'])
        self.assertIn('footage', next(step for step in steps if step.name == 'render').needs)
        self.assertEqual(runtime_plan('reel', 'Create an illustrated draft reel')[0].adapter, 'reel-script')

    def test_stills_fail_and_new_claims_cannot_enter_the_edit_plan(self):
        with self.assertRaisesRegex(ValueError, 'Slideshow gate'):
            check_shot({'pairs': 14, 'motion_pair_ratio': .14}, 'Misting')
        with TemporaryDirectory() as work:
            path = Path(work)
            with self.assertRaisesRegex(ValueError, 'authorized media project'):
                source(path, path, 'Create a reel about water')
            shots = [{'action': action, 'description': action, 'narration': f'Approved {action}'}
                     for action in ('enter', 'search', 'hop', 'follow', 'discover', 'cheer')]
            result = read(plan(path, {'title': 'Action reel', 'scenes': shots}, {}, {'shot_seconds': 3, 'id': 'style'}))
            self.assertEqual(result['hook']['source_index'], 2)
            self.assertEqual(result['scenes'][-1]['narration'], 'Approved cheer')
            self.assertEqual(set(shot['narration'] for shot in result['scenes']), set(shot['narration'] for shot in shots))

    def test_caption_groups_keep_scene_boundaries_and_approved_spelling(self):
        scenes = [{'narration': 'Nori jumps!', 'heading': 'Jump'}, {'narration': 'A shiny balloon.', 'heading': 'Reveal'}]
        timeline = [{'start': 0, 'end': 1000}, {'start': 1000, 'end': 3000}]
        words = [{'text': text, 'startMs': start, 'endMs': start+300}
                 for text, start in (('Nory', 100), ('jumps.', 550), ('A', 1050), ('shiny', 1400), ('balloon', 1900))]
        result = align_words(words, scenes, timeline)
        self.assertEqual([(word['text'], word['group']) for word in result],
                         [('Nori', 0), ('jumps!', 0), ('A', 1), ('shiny', 1), ('balloon.', 1)])
        self.assertEqual([word['startMs'] for word in result], [word['startMs'] for word in words])
        with self.assertRaisesRegex(ValueError, 'do not align'):
            align_words(words[:-1], scenes, timeline)
