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
from cloud_core.app import claude_skill_router
from cloud_core.app.device_bus import DeviceManager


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
