from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core.capabilities.launch_proof import SECURITY, preview_integrity, verify
from core.capabilities.orchestration import _audit
from core.capabilities.reel_factory import read, write
from core.capabilities.router import workstation_workflow
from core.capabilities.workflows import runtime_plan


class LaunchProofTests(unittest.TestCase):
    def test_primary_browser_receipt_alone_cannot_pass_bilingual_launch_proof(self):
        with TemporaryDirectory() as work:
            root = Path(work).resolve()
            ident = '20261128-162547-7ad49108'
            source = root / 'var' / 'skill-runs' / ident
            source.mkdir(parents=True)
            site = root / '.jarvis' / 'website-demos' / ident / 'index.html'
            site.parent.mkdir(parents=True)
            site.touch()
            facts = source / 'facts.json'
            facts.touch()
            (source / 'alternate-facts.json').touch()
            write(source / 'trace.json', {
                'workflow': 'website-factory', 'status': 'passed',
                'output': site.relative_to(root).as_posix(), 'facts': facts.relative_to(root).as_posix(),
            })
            job = root / 'proof'
            job.mkdir()

            def primary_receipt_only(_root, _job, _dist, _facts):
                folder = job / 'website-qa'
                folder.mkdir()
                views = {}
                for label in ('desktop', 'mobile', 'narrow'):
                    (folder / f'{label}.png').touch()
                    views[label] = {'checks': {'locale_switch': True, 'static_security': True}}
                write(folder / 'report.json', {'viewports': views})

            with self.assertRaisesRegex(ValueError, 'Local preview proof failed'):
                verify(root, job, f'Verify launch readiness for website run {ident}', primary_receipt_only)
            self.assertIn('alternate-qa/report.json', read(job / 'launch-proof.json')['browser_error'])

    @patch('core.capabilities.website_review.review', return_value=True)
    def test_bilingual_audit_requires_the_alternate_page_and_facts(self, review):
        with TemporaryDirectory() as work:
            root = Path(work)
            facts = root / 'facts.json'
            other_facts = root / 'alternate-facts.json'
            other_facts.touch()
            dist = root / 'dist'
            (dist / 'alternate').mkdir(parents=True)
            with self.assertRaisesRegex(RuntimeError, 'Bilingual QA'):
                _audit(root, root, dist, facts)
            review.assert_not_called()

            (dist / 'alternate' / 'index.html').touch()
            _audit(root, root, dist, facts)
            primary, alternate = review.call_args_list
            self.assertEqual(primary.kwargs['locale_target'], 'alternate/index.html')
            self.assertEqual(alternate.args[1], other_facts)
            self.assertEqual(alternate.kwargs, {'entry': 'alternate/index.html', 'locale_target': 'index.html'})

            other_facts.unlink()
            review.reset_mock()
            with self.assertRaisesRegex(RuntimeError, 'Bilingual QA'):
                _audit(root, root, dist, facts)
            review.assert_not_called()

    def test_routing_and_fixed_security_scope(self):
        request = 'Verify launch readiness for website run 20261128-162547-7ad49108'
        self.assertEqual(workstation_workflow(request), 'launch-proof')
        self.assertEqual(runtime_plan('launch-proof', request)[0].adapter, 'launch-proof')
        self.assertEqual(len({key for key, _ in SECURITY}), 20)

    def test_preview_scan_records_asset_changes_and_redacts_values(self):
        with TemporaryDirectory() as work:
            folder = Path(work).resolve()
            site = folder / 'index.html'
            site.write_text('<main>Private preview</main>', encoding='utf-8')
            first = preview_integrity(folder)
            self.assertEqual(first['flagged_files'], [])
            (folder / '.env.example-copy').write_text('fixture', encoding='utf-8')
            site.write_bytes(b'-----BEGIN ' + b'PRIVATE KEY-----' + b' fixture bytes only')
            second = preview_integrity(folder)
            self.assertEqual(second['flagged_files'], ['.env.example-copy', 'index.html'])
            self.assertNotEqual(first['sha256'], second['sha256'])
            self.assertNotIn('fixture bytes', str(second))
