from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.capabilities.launch_proof import SECURITY, preview_integrity
from core.capabilities.router import workstation_workflow
from core.capabilities.workflows import runtime_plan


class LaunchProofTests(unittest.TestCase):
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
