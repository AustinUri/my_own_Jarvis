import asyncio
import base64
from contextlib import closing, ExitStack
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from cloud_core.app import admin, admin_identity as identity, main, management, phone_pairing
from cloud_core.app import claude_skill_router, learning
from cloud_core.app.device_bus import DeviceManager
from core.capabilities import learning_contract as contract


class AdminTests(unittest.TestCase):
    password = 'synthetic enrollment phrase'
    seed = b'synthetic-factor-key'
    recovery = 'synthetic one-time recovery fixture'
    instant = 1800000000
    origin = {'Origin': admin.ORIGIN}
    website_run = '20261128-162547-7ad49108'
    job = 'f' * 32

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        root = Path(self.stack.enter_context(TemporaryDirectory())).resolve()
        devices = root / 'devices.json'
        devices.write_text(json.dumps({'reader': {'token_sha256': phone_pairing._token_hash('fixture-device')}}),
                           encoding='utf-8')
        config = root / 'management.json'
        config.write_text(json.dumps({'businesses': {'shop': {'name': 'Fixture Shop', 'website_runs': [self.website_run]}},
                                      'grants': {'reader': {'shop': 'approver'}}}), encoding='utf-8')
        self.stack.enter_context(patch.dict(os.environ, {
            'JARVIS_ADMIN_DB': str(root / 'admin.sqlite3'), 'JARVIS_BOOTSTRAP_TOKEN': 'fixture-bootstrap',
            'JARVIS_MANAGEMENT_CONFIG': str(config),
        }))
        self.stack.enter_context(patch.object(phone_pairing, 'DEVICES_FILE', devices))
        self.clock = self.stack.enter_context(patch.object(identity, 'now', return_value=self.instant))
        identity.initialize()
        with identity.transaction(write=True) as db:
            for person, role in (('founder', 'owner'), ('manager', 'admin'), ('operator', 'daily')):
                identity.create_user(db, person, role, self.password, self.seed, self.recovery, 0)
        self.queue = config.with_suffix('.sqlite3')
        with closing(management.connection(self.queue)) as db, db:
            db.execute('INSERT INTO management_jobs VALUES(?,?,?,?,?,NULL)',
                       (self.job, 'shop', 'a' * 32, self.website_run, 'awaiting-approval'))
        self.client = self.browser()

    def browser(self):
        return self.stack.enter_context(TestClient(admin.app, base_url=admin.ORIGIN.replace('http:', 'https:'),
                                                   client=('127.0.0.1', 49152)))

    def code(self):
        return identity.otp(self.seed, self.clock.return_value // 30)

    def login(self, name, client=None, **overrides):
        return (client or self.client).post('/api/login', headers=self.origin, json={
            'name': name, 'password': self.password, 'code': self.code(), **overrides,
        })

    def action(self, command, target='', client=None, fresh=True):
        if fresh:
            self.clock.return_value += 30
        return (client or self.client).post('/api/action', headers=self.origin,
                                            json={'action': command, 'target': target, 'code': self.code()})

    def test_roles_mfa_replay_origin_and_no_device_or_bootstrap_admin(self):
        for bearer in ('fixture-bootstrap', 'fixture-device'):
            self.assertEqual(self.client.get('/api/status', headers={'Authorization': 'Bearer ' + bearer}).status_code, 401)
        self.assertEqual(self.client.get('/api/status', headers={'Host': 'public.example'}).status_code, 403)
        self.assertEqual(self.client.post('/api/login', json={}).status_code, 403)
        self.assertEqual(self.login('founder', code='wrong').json(), {'error': 'Invalid administration request.'})
        self.assertEqual(self.login('founder', password='wrong').status_code, 401)
        signed_in = self.login('founder')
        self.assertEqual(signed_in.status_code, 200)
        for attribute in ('HttpOnly', 'Secure', 'SameSite=strict'):
            self.assertIn(attribute, signed_in.headers['Set-Cookie'])
        self.assertEqual(self.login('founder', self.browser()).status_code, 401)
        self.assertEqual(self.action('stop', fresh=False).status_code, 401)
        self.assertEqual(self.action('stop').status_code, 200)
        self.assertTrue(identity.stopped())
        self.assertEqual(self.client.get('/api/status').json()['integrations']['phonebox_remote_commands'], 'disabled')
        self.assertEqual(self.client.post('/api/action', headers=self.origin, json={
            'action': 'stop', 'code': self.code(), 'role': 'owner',
        }).status_code, 422)
        self.assertEqual(self.client.get('/').status_code, 200)

    def test_admin_cannot_escalate_daily_cannot_administer_and_revocation_works(self):
        owner, daily = self.browser(), self.browser()
        self.assertEqual(self.login('founder', owner).status_code, 200)
        self.assertEqual(self.login('operator', daily).status_code, 200)
        self.assertEqual(daily.get('/api/status').json(), {'name': 'operator', 'role': 'daily'})
        self.assertEqual(self.action('stop', client=daily).status_code, 403)
        self.assertEqual(self.login('manager').status_code, 200)
        self.assertEqual(self.action('disable-user', 'founder').status_code, 403)
        self.assertEqual(self.action('resume').status_code, 403)
        self.assertEqual(self.action('approve', self.job).status_code, 403)
        session = owner.get('/api/status').json()['session_id']
        self.assertEqual(self.action('revoke-session', session).status_code, 404)
        self.assertEqual(owner.get('/api/status').status_code, 200)
        self.assertEqual(self.action('disable-user', 'operator', client=owner).status_code, 200)
        self.assertEqual(daily.get('/api/status').status_code, 401)
        self.assertEqual(self.action('revoke-device', 'reader', client=owner).status_code, 200)
        self.assertFalse(phone_pairing.validate_device_token('reader', 'Bearer fixture-device'))
        self.assertFalse(phone_pairing.validate_device_token('reader', 'Bearer fixture-bootstrap'))
        self.assertEqual(self.action('revoke-session', session, client=owner).status_code, 200)
        self.assertEqual(owner.get('/api/status').status_code, 401)

    def test_emergency_stop_and_step_up_approvals_reach_device_bus_and_queue(self):
        self.assertEqual(self.login('founder').status_code, 200)
        with TestClient(main.app) as cloud:
            self.assertEqual(cloud.get('/api/status').status_code, 404)
            self.assertEqual(cloud.post('/api/v1/devices/reader/jobs',
                headers={'Authorization': 'Bearer fixture-bootstrap'},
                json={'job_type': 'claude_code', 'payload': {'mode': 'fix'}}).status_code, 403)
            self.assertEqual(cloud.post('/api/v1/management/reader/businesses/shop/jobs/' + self.job + '/decision',
                headers={'Authorization': 'Bearer fixture-device'}, json={'approved': True}).status_code, 403)
        self.assertEqual(self.action('stop').status_code, 200)
        bus = DeviceManager()
        bus.connections['reader'] = AsyncMock()
        with self.assertRaisesRegex(ConnectionError, 'paused'):
            asyncio.run(bus.request('reader', 'phone.call', {}))
        self.assertEqual(self.action('approve', self.job).status_code, 409)
        self.assertEqual(self.action('resume').status_code, 200)
        self.assertEqual(self.action('approve', self.job).status_code, 200)
        with closing(sqlite3.connect(self.queue)) as db:
            self.assertEqual(db.execute('SELECT status FROM management_jobs').fetchone()[0], 'queued')
        self.assertEqual(self.action('approve', self.job).status_code, 404)
        self.assertIn('approve', [item['event'] for item in self.client.get('/api/status').json()['audit']])
        with (patch.object(claude_skill_router.device_manager, 'is_connected', return_value=True),
              patch.object(claude_skill_router.device_manager, 'request', new_callable=AsyncMock) as request):
            request.return_value = {'ok': True, 'text': 'fixture'}
            asyncio.run(claude_skill_router.try_handle_claude_skill('Claude, fix this', 'uri-windows'))
            self.assertTrue(request.await_args.args[2]['remote'])

    def test_website_brief_review_is_tenant_scoped_and_never_dispatches(self):
        lead = '12345678901234567'
        stored = {'id': lead, 'teamsIds': ['fixture-team']}

        def crm_transport(_profile, method, path, data=None):
            if method in ('POST', 'PUT'):
                stored.update(data)
            return {'list': [stored.copy()]} if path.startswith('Lead?') else stored.copy()

        self.assertEqual(self.login('founder').status_code, 200)
        crm = management.crm
        auth = {'Authorization': 'Bearer fixture-device'}
        base = '/api/v1/management/reader/businesses'
        briefs = base + '/shop/crm/website-requests'
        form = {'name': 'Synthetic bilingual website', 'notes': 'Draft brief'}
        with (patch.object(crm, 'profile_for', return_value={'team': 'fixture-team'}),
              patch.object(crm, 'call', side_effect=crm_transport), TestClient(main.app) as cloud):
            self.assertEqual(cloud.post(briefs, headers=auth, json=form).status_code, 200)
            self.assertEqual(cloud.get(briefs, headers=auth).json()['records'][0]['approval'], 'draft')
            submit = briefs + '/' + lead + '/submit'
            self.assertEqual(cloud.post(submit.replace('/shop/', '/other/'), headers=auth).status_code, 403)
            for _ in range(2):
                self.assertEqual(cloud.post(submit, headers=auth).status_code, 202)
            approval, = [row for row in self.client.get('/api/status').json()['approvals'] if row['website_brief']]
            self.assertEqual(approval['website_brief'], lead)
            review = '/api/website-brief/' + approval['id']
            self.assertEqual(self.browser().get(review).status_code, 403)
            self.assertEqual(self.client.get(review).json(), form)
            self.assertEqual(cloud.post(briefs.replace('website-requests', 'leads'),
                                       headers=auth, json={**form, 'id': lead}).status_code, 409)
            self.assertEqual(self.action('decline', approval['id']).status_code, 200)
            self.assertEqual(cloud.post(briefs, headers=auth,
                                       json={**form, 'id': lead, 'notes': 'Revised brief'}).status_code, 200)
            self.assertEqual(cloud.post(submit, headers=auth).status_code, 202)
            revision, = [row for row in self.client.get('/api/status').json()['approvals'] if row['website_brief']]
            self.assertNotEqual(revision['id'], approval['id'])
            self.assertEqual(self.action('approve', approval['id']).status_code, 404)
            self.assertEqual(self.action('approve', revision['id']).status_code, 200)
            row, = cloud.get(briefs, headers=auth).json()['records']
            self.assertEqual((row['notes'], row['approval'], row['editable']), ('Revised brief', 'approved', False))
            jobs = cloud.get(base, headers=auth).json()['businesses'][0]['jobs']
            self.assertNotIn(revision['id'], {job['id'] for job in jobs})

    def test_command_deck_requires_paired_grant_and_enforces_lockdown(self):
        endpoint = '/api/v1/command-deck/reader'
        auth = {'Authorization': 'Bearer fixture-device'}
        device = management.device_manager
        with (patch.dict(os.environ, {'JARVIS_COMMAND_DECK_DEVICES': ''}),
              patch.object(device, 'request', new_callable=AsyncMock) as request, TestClient(main.app) as cloud):
            self.assertEqual(cloud.get(endpoint).status_code, 401)
            self.assertEqual(cloud.get(endpoint, headers=auth).status_code, 403)
            with patch.dict(os.environ, {'JARVIS_COMMAND_DECK_DEVICES': 'reader'}):
                bootstrap = {'Authorization': 'Bearer fixture-bootstrap'}
                self.assertEqual(cloud.get(endpoint, headers=bootstrap).status_code, 401)
                request.return_value = {'ok': True, 'actions': ['youtube', 'untrusted']}
                self.assertEqual(cloud.get(endpoint, headers=auth).json(), {'status': 'ready', 'actions': ['youtube']})
                self.assertEqual(cloud.post(endpoint, headers=auth, json={'action': 'shell'}).status_code, 422)
                self.assertEqual(cloud.post(endpoint, headers=auth, json={'action': 'youtube', 'url': 'https://example.test'}).status_code, 422)
                with identity.transaction(write=True) as db:
                    db.execute('UPDATE controls SET stopped=1 WHERE id=1')
                self.assertEqual(cloud.post(endpoint, headers=auth, json={'action': 'youtube'}).status_code, 423)
                self.assertEqual(cloud.get(endpoint, headers=auth).json()['status'], 'locked')
                self.assertEqual(request.await_count, 1)
                with identity.transaction(write=True) as db:
                    db.execute('UPDATE controls SET stopped=0 WHERE id=1')
                request.return_value = {'ok': True}
                acknowledged = cloud.post(endpoint, headers=auth, json={'action': 'youtube'})
                self.assertEqual(acknowledged.status_code, 200)
                self.assertEqual(acknowledged.json()['state'], 'acknowledged')
                request.assert_awaited_with('uri-windows', 'command_deck', {'action': 'youtube'}, timeout=5)
                request.return_value = {'ok': False, 'reason': 'desktop-locked'}
                self.assertEqual(cloud.get(endpoint, headers=auth).json()['reason'], 'desktop-locked')
                rejected = cloud.post(endpoint, headers=auth, json={'action': 'youtube'})
                self.assertEqual(rejected.status_code, 409)
                self.assertEqual(rejected.json()['detail'], {'reason': 'desktop-locked'})
                request.return_value = {'ok': False, 'reason': ['invalid']}
                self.assertEqual(cloud.get(endpoint, headers=auth).json()['reason'], 'catalog-unsupported')
                request.return_value = {'ok': False, 'actions': ['youtube']}
                self.assertEqual(cloud.get(endpoint, headers=auth).json()['actions'], [])
                request.side_effect = TimeoutError
                self.assertEqual(cloud.get(endpoint, headers=auth).json()['reason'], 'catalog-timeout')
                self.assertEqual(cloud.post(endpoint, headers=auth, json={'action': 'youtube'}).status_code, 504)
                request.side_effect = ConnectionError
                self.assertEqual(cloud.post(endpoint, headers=auth, json={'action': 'youtube'}).status_code, 504)
                with identity.transaction() as db:
                    self.assertEqual(db.execute("SELECT target FROM audit WHERE event='command-deck-unconfirmed'").fetchone()[0],
                                     'youtube')

    def test_audio_mixer_only_routes_typed_session_actions_for_granted_devices(self):
        endpoint = '/api/v1/command-deck/reader/mixer'
        auth = {'Authorization': 'Bearer fixture-device'}
        target = 'a' * 24
        with (patch.dict(os.environ, {'JARVIS_COMMAND_DECK_DEVICES': 'reader'}),
              patch.object(management.device_manager, 'request', new_callable=AsyncMock) as request,
              TestClient(main.app) as cloud):
            self.assertEqual(cloud.get(endpoint).status_code, 401)
            self.assertEqual(cloud.post(endpoint, headers=auth, json={
                'action': 'volume', 'target': target, 'value': True}).status_code, 422)
            self.assertEqual(cloud.post(endpoint, headers=auth, json={
                'action': 'mute', 'target': target, 'value': 0}).status_code, 422)
            self.assertEqual(cloud.post(endpoint, headers=auth, json={
                'action': 'toggle-global', 'target': target}).status_code, 422)
            for action in ('select-output', 'select-microphone'):
                self.assertEqual(cloud.post(endpoint, headers=auth, json={
                    'action': action, 'target': target, 'value': 'arbitrary device'}).status_code, 422)
            with identity.transaction(write=True) as db:
                db.execute('UPDATE controls SET stopped=1 WHERE id=1')
            self.assertEqual(cloud.get(endpoint, headers=auth).status_code, 423)
            request.assert_not_awaited()
            with identity.transaction(write=True) as db:
                db.execute('UPDATE controls SET stopped=0 WHERE id=1')
            request.return_value = {'ok': True, 'volume': 72, 'muted': False}
            reply = cloud.post(endpoint, headers=auth, json={'action': 'volume', 'target': target, 'value': 72})
            self.assertEqual(reply.json(), {'ok': True, 'volume': 72, 'muted': False})
            request.assert_awaited_once_with('uri-windows', 'audio_mixer',
                                             {'action': 'volume', 'target': target, 'value': 72}, timeout=22)
            for action in ('select-output', 'select-microphone'):
                request.reset_mock()
                request.return_value = {'ok': True, 'selected': target, 'internal': 'fixture'}
                reply = cloud.post(endpoint, headers=auth, json={'action': action, 'target': target})
                self.assertEqual(reply.json(), {'ok': True, 'selected': target})
                request.assert_awaited_once_with('uri-windows', 'audio_mixer',
                                                 {'action': action, 'target': target}, timeout=22)
            request.return_value = {'ok': False, 'reason': 'endpoint-kind-mismatch'}
            self.assertEqual(cloud.post(endpoint, headers=auth, json={
                'action': 'select-output', 'target': target}).json(), {'detail': {'reason': 'endpoint-kind-mismatch'}})

    def test_recovery_rotates_factor_and_revokes_previous_sessions(self):
        self.assertEqual(self.login('founder').status_code, 200)
        new_phrase = 'different synthetic passphrase'
        new_seed = b'different-synthetic-factor'
        def recover(recovery):
            with (patch.object(admin.os, 'isatty', return_value=True),
                  patch.object(admin.getpass, 'getpass', side_effect=[self.password, recovery, new_phrase, new_phrase]),
                  patch.object(identity, 'setup_factor', return_value=(new_seed, self.instant // 30)),
                  patch('builtins.print')):
                admin.enrollment('recover', 'founder', 'owner')
        recover(self.recovery)
        self.assertEqual(self.client.get('/api/status').status_code, 401)
        with self.assertRaisesRegex(ValueError, 'Recovery denied'):
            recover(self.recovery)
        self.clock.return_value += 30
        new_code = identity.otp(new_seed, self.clock.return_value // 30)
        self.assertEqual(self.login('founder', password=new_phrase, code=new_code).status_code, 200)

    def test_learning_queue_live_transport_owner_stepup_persistence_and_rollback(self):
        live = os.getenv('JARVIS_D02_LIVE') == '1'
        self.stack.enter_context(patch.dict(os.environ, {'JARVIS_CONTROLLED_LEARNING': '1'}))
        devices = phone_pairing.DEVICES_FILE
        records = json.loads(devices.read_text(encoding='utf-8'))
        records[contract.WORKER] = {'token_sha256': phone_pairing._token_hash('fixture-learning-device')}
        devices.write_text(json.dumps(records), encoding='utf-8')
        self.assertEqual(self.login('founder').status_code, 200)
        self.assertEqual(self.action('learning-train', fresh=False).status_code, 401)
        manager = self.browser()
        self.assertEqual(self.login('manager', manager).status_code, 200)
        self.assertEqual(self.action('learning-train', client=manager).status_code, 403)
        self.assertEqual(self.action('learning-train').status_code, 200)
        self.assertEqual(self.client.get('/api/status').json()['learning']['jobs'][0]['state'], 'queued')

        def complete(socket, mode):
            job = socket.receive_json()
            self.assertEqual(job['job_type'], contract.JOB_TYPE)
            self.assertEqual(job['payload']['mode'], mode)
            if live:
                from cloud_client.windows_device import process_job

                class Socket:
                    async def send(self, raw):
                        socket.send_json(json.loads(raw))

                asyncio.run(process_job(Socket(), job))
            else:
                socket.send_json({
                    'type': 'job_result', 'job_id': job['job_id'], 'ok': True,
                    'revision': contract.REVISION, 'baseline': [0, 0], 'incumbent': [0, 0],
                    'candidate': [3, 3], 'flags': list(contract.FLAGS), 'calls': 10,
                    'token_bound': 15000, 'tokens': 2000,
                    'artifacts': {'candidate-holdout': 'a' * 64},
                    'stages': [{'name': name, 'fallback': False} for name in ('inv1', 'dom1', 'c1')],
                    'skills': [{'id': 'pricing-strategy/pricing-strategy', 'sha256': 'a' * 64, 'bytes_in_context': 500}],
                })
            import time
            for _ in range(35):
                data = self.client.get('/api/status').json()['learning']['jobs'][0]
                if data['state'] != 'running':
                    return data
                time.sleep(0.05)
            self.fail('Oracle did not persist the Device Bus result.')

        with TestClient(main.app) as cloud:
            endpoint = '/api/v1/ws/uri-windows?device_type=windows'
            with cloud.websocket_connect(endpoint, headers={'Authorization': 'Bearer fixture-bootstrap'}) as legacy:
                self.assertEqual(legacy.receive_json()['type'], 'welcome')
                self.assertFalse(self.client.get('/api/status').json()['learning']['worker_authorized'])
            self.assertEqual(cloud.post('/api/v1/devices/uri-windows/jobs',
                headers={'Authorization': 'Bearer fixture-bootstrap'},
                json={'job_type': contract.JOB_TYPE, 'payload': {'mode': 'train'}}).status_code, 403)
            with cloud.websocket_connect(endpoint, headers={'Authorization': 'Bearer fixture-learning-device'}) as worker:
                self.assertEqual(worker.receive_json()['type'], 'welcome')
                trained = complete(worker, 'train')
                self.assertEqual(trained['state'], 'awaiting-owner', trained)
                version = trained['id']
                self.assertIsNone(self.client.get('/api/status').json()['learning']['active'])
                self.assertEqual(self.action('learning-approve', version, client=manager).status_code, 403)
                self.assertEqual(self.action('learning-approve', version).status_code, 200)
        self.assertEqual(self.action('learning-verify').status_code, 200)
        with TestClient(main.app) as cloud:
            with cloud.websocket_connect(endpoint, headers={'Authorization': 'Bearer fixture-learning-device'}) as worker:
                self.assertEqual(worker.receive_json()['type'], 'welcome')
                verified = complete(worker, 'verify')
                self.assertEqual(verified['state'], 'verified', verified)
                self.assertEqual(verified['base'], version)
            if live:
                for item in (trained, verified):
                    print('D02', item['mode'], {key: item['evidence'][key] for key in
                          ('baseline', 'candidate', 'flags', 'calls', 'tokens')})
        self.assertEqual(self.action('learning-rollback', version).status_code, 200)
        with identity.transaction() as db:
            self.assertIsNone(learning.active(db))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE event LIKE 'learning-%'").fetchone()[0], 8)

    def test_learning_rejects_permission_changes_and_out_of_budget_evidence(self):
        report = {'ok': True, 'revision': contract.REVISION, 'flags': ['modify-permissions'],
                  'baseline': [0, 0], 'incumbent': [0, 0], 'candidate': [3, 3],
                  'calls': contract.MAX_CALLS, 'token_bound': contract.TOKEN_BUDGET}
        self.assertEqual(learning.evidence(report), {'error': 'invalid-learning-evidence'})
        report.update(flags=list(contract.FLAGS), token_bound=contract.TOKEN_BUDGET + 1)
        self.assertEqual(learning.evidence(report), {'error': 'invalid-learning-evidence'})

    def test_mobile_admin_origin_requires_a_paired_grant_and_trusted_https_proxy(self):
        host = 'admin.example.test'
        origin = 'https://' + host
        self.stack.enter_context(patch.dict(os.environ, {
            'JARVIS_ADMIN_HTTPS_ORIGIN': origin, 'JARVIS_ADMIN_MOBILE_DEVICES': 'reader',
        }))
        endpoint = '/api/v1/device/reader/admin-access'
        with TestClient(main.app) as cloud:
            self.assertEqual(cloud.get(endpoint).status_code, 401)
            self.assertEqual(cloud.get(endpoint, headers={'Authorization': 'Bearer fixture-bootstrap'}).status_code, 401)
            response = cloud.get(endpoint, headers={'Authorization': 'Bearer fixture-device'})
            self.assertEqual(response.json(), {'url': origin + '/'})
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            with patch.dict(os.environ, {'JARVIS_ADMIN_MOBILE_DEVICES': ''}):
                self.assertEqual(cloud.get(endpoint, headers={'Authorization': 'Bearer fixture-device'}).status_code, 403)
        transport = {'Host': host, 'X-Jarvis-Admin-Transport': 'verified-client-tls',
                     'X-Forwarded-Proto': 'https'}
        self.assertEqual(self.client.get('/', headers={'Host': host}).status_code, 403)
        self.assertEqual(self.client.get('/', headers=transport).status_code, 200)
        navigation = {'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'navigate',
                      'Sec-Fetch-Dest': 'document'}
        self.assertEqual(self.client.get('/', headers={**transport, **navigation}).status_code, 200)
        self.assertEqual(self.client.get('/', headers=navigation).status_code, 403)
        self.assertEqual(self.client.get('/', headers={**transport, **navigation,
                         'Sec-Fetch-Dest': 'iframe'}).status_code, 403)
        self.assertEqual(self.client.get('/api/status', headers={**transport, **navigation}).status_code, 403)
        guest = self.client.get('/api/status', headers=transport)
        self.assertEqual(guest.status_code, 401)
        with TestClient(admin.app, base_url=origin, client=('203.0.113.8', 5000)) as remote:
            self.assertEqual(remote.get('/', headers=transport).status_code, 403)
        payload = {'name': 'founder', 'password': self.password, 'code': self.code()}
        self.assertEqual(self.client.post('/api/login', json=payload,
                         headers={**transport, **navigation, 'Origin': origin}).status_code, 403)
        self.assertEqual(self.client.post('/api/login', json=payload,
                         headers={**transport, 'Origin': admin.ORIGIN}).status_code, 403)
        self.assertEqual(self.client.post('/api/login', json=payload,
                         headers={**transport, 'Origin': origin}).status_code, 200)

    def test_sign_in_throttling_and_idle_expiry(self):
        self.assertEqual(self.login('founder').status_code, 200)
        self.clock.return_value += identity.IDLE + 1
        self.assertEqual(self.client.get('/api/status').status_code, 401)
        for _ in range(5):
            self.assertEqual(self.login('operator', password='wrong').status_code, 401)
        self.assertEqual(self.login('operator').status_code, 429)

    def test_pairing_code_attempts_are_bounded_and_cannot_replace_existing_device(self):
        bootstrap = {'Authorization': 'Bearer fixture-bootstrap'}
        with TestClient(main.app) as cloud:
            self.assertFalse(phone_pairing.validate_device_token('reader', 'Bearer fixture-bootstrap'))
            self.assertTrue(phone_pairing.validate_device_token('uri-windows', 'Bearer fixture-bootstrap'))
            code = cloud.post('/api/v1/pairing/create', headers=bootstrap).json()['code']
            key = base64.b64encode(b'fixture-public-material' * 3).decode()
            payload = {'code': code, 'device_id': 'reader', 'device_name': 'Fixture', 'platform': 'android',
                       'public_key': key}
            self.assertEqual(cloud.post('/api/v1/pairing/claim', json=payload).status_code, 409)
            code = cloud.post('/api/v1/pairing/create', headers=bootstrap).json()['code']
            wrong = '000000' if code != '000000' else '000001'
            payload['device_id'] = 'unused-identity'
            for _ in range(10):
                denied = cloud.post('/api/v1/pairing/claim', json={**payload, 'code': wrong})
                self.assertEqual(denied.status_code, 401)
            self.assertEqual(cloud.post('/api/v1/pairing/claim', json={**payload, 'code': code}).status_code, 401)
