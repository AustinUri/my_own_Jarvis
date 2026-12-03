import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from cloud_core.app import main, management, phone_pairing


class ManagementTests(unittest.TestCase):
    def test_offline_queue_persists_and_enforces_device_tenant_and_role(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / 'management.json'
            devices = root / 'devices.json'
            run = '20261128-162547-7ad49108'
            config.write_text(json.dumps({
                'businesses': {'one': {'name': 'Fictional One', 'website_runs': [run]},
                               'two': {'name': 'Fictional Two', 'website_runs': []}},
                'grants': {'a': {'one': 'operator'}, 'b': {'two': 'approver'},
                           'reviewer': {'one': 'approver'}},
            }), encoding='utf-8')
            devices.write_text(json.dumps({identity: {'token_sha256': phone_pairing._token_hash(identity + '-local')}
                                          for identity in ('a', 'b', 'reviewer')}), encoding='utf-8')
            def auth(identity):
                return {'Authorization': f'Bearer {identity}-local'}

            with (patch.dict(os.environ, {'JARVIS_MANAGEMENT_CONFIG': str(config),
                                          'JARVIS_BOOTSTRAP_TOKEN': 'bootstrap-local'}),
                  patch.object(phone_pairing, 'DEVICES_FILE', devices),
                  TestClient(main.app) as client):
                url = '/api/v1/management'
                self.assertEqual(client.get(f'{url}/a/businesses', headers=auth('bootstrap')).status_code, 401)
                self.assertEqual(client.get(f'{url}/a/businesses', headers=auth('b')).status_code, 401)
                self.assertEqual([b['id'] for b in client.get(f'{url}/a/businesses', headers=auth('a')).json()['businesses']], ['one'])
                payload = {'website_run': run, 'request_id': 'a' * 32}
                self.assertEqual(client.post(f'{url}/a/businesses/two/jobs', headers=auth('a'), json=payload).status_code, 403)
                endpoint = f'{url}/a/businesses/one/jobs'
                requested = client.post(endpoint, headers=auth('a'), json=payload)
                self.assertEqual(requested.status_code, 202)
                job = requested.json()['id']
                self.assertEqual(client.post(endpoint, headers=auth('a'), json=payload).json()['id'], job)
                decision = {'approved': True}
                self.assertEqual(client.post(f'{endpoint}/{job}/decision', headers=auth('a'), json=decision).status_code, 403)
                self.assertEqual(client.post(f'{url}/b/businesses/two/jobs/{job}/decision',
                                             headers=auth('b'), json=decision).status_code, 409)
                reviewer = f'{url}/reviewer/businesses/one/jobs/{job}/decision'
                self.assertEqual(client.post(reviewer, headers=auth('reviewer'), json=decision).json()['status'], 'queued')
                self.assertEqual(client.get(f'{url}/b/businesses', headers=auth('b')).json()['businesses'][0]['jobs'], [])
            with (patch.dict(os.environ, {'JARVIS_MANAGEMENT_CONFIG': str(config)}),
                  patch.object(phone_pairing, 'DEVICES_FILE', devices),
                  TestClient(main.app) as restarted):
                result = restarted.get(f'{url}/a/businesses', headers=auth('a')).json()
                self.assertFalse(result['worker_online'])
                self.assertEqual(result['businesses'][0]['jobs'][0]['status'], 'queued')
                with patch.object(management.device_manager, 'request', new_callable=AsyncMock) as worker:
                    worker.return_value = {'ok': True, 'receipt': run, 'private_data': 'must remain private',
                                           'report': {'source_run': run, 'status': 'pass'},
                                           'preview': 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrzsAAAAASUVORK5CYII='}
                    asyncio.run(management.dispatch_one())
                    worker.assert_awaited_once_with('uri-windows', 'management_website_qa', {'website_run': run}, timeout=150)
                response = restarted.get(f'{url}/a/businesses', headers=auth('a')).json()
                receipt = response['businesses'][0]['jobs'][0]
                self.assertEqual(receipt['receipt'], run)
                self.assertEqual(receipt['status'], 'passed')
                self.assertEqual(receipt['has_artifact'], 1)
                self.assertNotIn('private_data', json.dumps(response))
                artifact = restarted.get(f'{url}/a/businesses/one/jobs/{job}/artifact', headers=auth('a'))
                self.assertEqual(artifact.json()['report'], {'source_run': run, 'status': 'pass',
                                                             'production_authorized': False, 'receipt': run})
                self.assertEqual(restarted.get(f'{url}/b/businesses/one/jobs/{job}/artifact',
                                               headers=auth('b')).status_code, 403)
                self.assertEqual(restarted.get(f'{url}/b/businesses/two/jobs/{job}/artifact',
                                               headers=auth('b')).status_code, 404)
