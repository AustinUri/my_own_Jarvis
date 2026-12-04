import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cloud_client.monitoring import claude_quota, codex_summary
from cloud_core.app import main, monitoring, phone_pairing
from cloud_core.app.monitoring_status import present
from core.config import AppConfig
from workspace.server import WorkspaceServer


class MonitoringTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)

    def test_collector_projects_only_quota_and_recent_task_states(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            day = root / self.now.astimezone().strftime('%Y/%m/%d')
            day.mkdir(parents=True)
            rows = [
                {'type': 'task_started', 'prompt': 'private fixture', 'turn_id': 'private ID'},
                {'type': 'task_complete'},
                {'type': 'token_count', 'rate_limits': {
                    'limit_id': 'codex', 'primary': {'used_percent': 63, 'window_minutes': 300,
                                                    'resets_at': (self.now + timedelta(hours=1)).timestamp()},
                    'secondary': {'used_percent': True}, 'credits': 'private fixture',
                }},
                {'type': 'token_count', 'rate_limits': {
                    'limit_id': 'different', 'primary': {'used_percent': 99},
                }},
            ]
            (day / 'session.jsonl').write_text('\n'.join(
                json.dumps({'type': 'event_msg', 'timestamp': self.now.isoformat(), 'payload': row}) for row in rows
            ), encoding='utf-8')
            quota, sessions = codex_summary(root, self.now)
            self.assertEqual(quota['windows'][0]['used_percent'], 63)
            self.assertEqual(quota['windows'][0]['window_minutes'], 300)
            self.assertEqual(len(quota['windows']), 1)
            self.assertEqual(sessions, {'running': 0, 'completed': 1, 'interrupted': 0})
            serialized = json.dumps([quota, sessions])
            for forbidden in ('private', 'prompt', 'turn_id', 'credits', 'session.jsonl'):
                self.assertNotIn(forbidden, serialized)
            self.assertEqual(codex_summary(root / 'absent', self.now), (None, None))

            manual = root / 'claude-usage.json'
            self.assertIsNone(claude_quota(manual, self.now))
            manual.write_text(json.dumps({'observed_at': self.now.isoformat(), 'primary': {'used_percent': 80},
                                          'extra': 'private fixture'}), encoding='utf-8')
            self.assertEqual(claude_quota(manual, self.now)['source'], 'claude-operator-snapshot')
            self.assertNotIn('private fixture', json.dumps(claude_quota(manual, self.now)))

    def test_freshness_never_carries_a_quota_as_current_past_reset(self):
        sample = {
            'sampled_at': self.now.isoformat(),
            'codex': {'observed_at': self.now.isoformat(), 'windows': [
                {'resets_at': self.now.isoformat()},
                {'resets_at': None},
            ]},
        }
        fresh = present(sample, self.now)
        self.assertEqual(fresh['status'], 'fresh')
        self.assertEqual([row['status'] for row in fresh['sample']['codex']['windows']], ['stale', 'fresh'])
        stale = present(sample, self.now + timedelta(seconds=901))
        self.assertEqual(stale['status'], 'stale')
        self.assertTrue(all(row['status'] == 'stale' for row in stale['sample']['codex']['windows']))
        self.assertEqual(present(None)['status'], 'unavailable')

    def test_oracle_device_permissions_strict_payload_and_replay(self):
        with TemporaryDirectory() as folder:
            devices = Path(folder) / 'devices.json'
            devices.write_text(json.dumps({
                name: {'token_sha256': phone_pairing._token_hash(f'{name}-fixture')}
                for name in ('pc', 'phone', 'unrelated')
            }), encoding='utf-8')
            config = {'JARVIS_MONITOR_PUBLISHER': 'pc', 'JARVIS_MONITOR_READERS': 'phone',
                      'JARVIS_BOOTSTRAP_TOKEN': 'bootstrap-fixture'}
            with (patch.dict(os.environ, config), patch.object(phone_pairing, 'DEVICES_FILE', devices),
                  patch.object(monitoring, '_latest', None), TestClient(main.app) as client):
                endpoint = '/api/v1/monitoring/'
                def auth(name):
                    return {'Authorization': f'Bearer {name}-fixture'}
                sample = {'sampled_at': self.now.isoformat(), 'cpu': 6.5, 'vram_total_mb': 8192}
                self.assertEqual(client.get(endpoint + 'phone', headers=auth('bootstrap')).status_code, 401)
                self.assertEqual(client.get(endpoint + 'phone', headers=auth('unrelated')).status_code, 401)
                self.assertEqual(client.get(endpoint + 'unrelated', headers=auth('unrelated')).status_code, 403)
                self.assertEqual(client.put(endpoint + 'phone', headers=auth('phone'), json=sample).status_code, 403)
                self.assertEqual(client.get(endpoint + 'phone', headers=auth('phone')).json()['status'], 'unavailable')
                invalid = client.put(endpoint + 'pc', headers=auth('pc'), json={**sample, 'prompt': 'fixture'})
                self.assertEqual(invalid.status_code, 422)
                self.assertEqual(client.put(endpoint + 'pc', headers=auth('pc'), json=sample).status_code, 200)
                self.assertEqual(client.put(endpoint + 'pc', headers=auth('pc'), json=sample).status_code, 409)
                response = client.get(endpoint + 'phone', headers=auth('phone'))
                self.assertEqual(response.headers['Cache-Control'], 'no-store')
                self.assertEqual(response.json()['sample']['cpu'], 6.5)
                self.assertEqual(response.json()['controls']['instructions'], 'disabled')
                self.assertEqual(response.json()['controls']['approvals'], 'disabled')
                self.assertEqual(client.post(endpoint + 'phone/instructions', headers=auth('phone')).status_code, 404)
                with patch.dict(os.environ, {'JARVIS_MONITOR_READERS': ''}):
                    self.assertEqual(client.get(endpoint + 'phone', headers=auth('phone')).status_code, 403)

    def test_windows_monitor_requires_local_same_site_dashboard(self):
        root = Path(__file__).resolve().parents[2]
        server = WorkspaceServer(root, AppConfig(), lambda _: None, lambda: {}, port=18931)
        url = '/api/monitoring/local'
        with patch('cloud_client.monitoring.snapshot', return_value={'sampled_at': self.now.isoformat(), 'cpu': 3}):
            with TestClient(server.app, base_url=server.origin) as remote:
                self.assertEqual(remote.get(url).status_code, 403)
            with TestClient(server.app, base_url=server.origin, client=('127.0.0.1', 49152)) as local:
                self.assertEqual(local.get(url, headers={'Sec-Fetch-Site': 'cross-site'}).status_code, 403)
                response = local.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers['Cache-Control'], 'no-store')
                self.assertEqual(response.json()['sample']['cpu'], 3)
