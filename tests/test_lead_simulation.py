import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.capabilities.lead_simulation import demo, handle_event, signature
from core.capabilities.router import workstation_workflow


class LeadSimulationTests(unittest.TestCase):
    def test_synthetic_demo_is_a_separate_route_with_no_delivery(self):
        self.assertEqual(workstation_workflow('Run the local WhatsApp lead simulation'), 'whatsapp-simulation')
        with TemporaryDirectory() as work:
            result = json.loads(demo(Path(work)).read_text(encoding='utf-8'))
            self.assertTrue(result['synthetic'])
            self.assertFalse(result['external_transport'])
            self.assertFalse(result['delivery_verified'])
            self.assertEqual(len(result['checks']), 7)
            self.assertTrue(all(case['status'] == 'pass' for case in result['checks']))

    def test_untrusted_events_do_not_create_actions_or_claim_an_id(self):
        key, seen = b'unit-test', set()
        valid = b'{"id":"synthetic-inquiry","kind":"inquiry","consent":true}'
        self.assertEqual(handle_event(valid + b' ', signature(valid, key), key, seen), ('invalid-signature-or-size', []))
        invalid = b'{"id":"customer-inquiry","kind":"booking","consent":true}'
        self.assertEqual(handle_event(invalid, signature(invalid, key), key, seen), ('invalid-event', []))
        self.assertFalse(seen)
