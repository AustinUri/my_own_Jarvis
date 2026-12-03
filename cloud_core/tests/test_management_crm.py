import base64
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient

from cloud_core.app import main, management_crm as api, phone_pairing


class CRMTransportTests(unittest.TestCase):
    def test_website_quote_projection_accepts_original_and_replay_aware_leads(self):
        quote = json.dumps({'currency':'ILS','listed_one_time':90,'listed_monthly':10})
        base = 'Website Factory contact 20261203-120000-12345678\n'
        tail = 'Consent recorded UTC: test\nQuote request: ' + quote + '\n\nVisitor message:\nFixture'
        leads = [{'id':'first', 'description':base+tail},
                 {'id':'second', 'description':base+'Inquiry fingerprint: synthetic\n'+tail}]
        with (patch.object(api,'profile_for',return_value={}), patch.object(api,'rows',side_effect=[[],leads])):
            result = api.list_records('alpha','quotes')['records']
        self.assertEqual([row['id'] for row in result],['first','second'])

    def test_rejects_any_origin_outside_the_two_private_transports(self):
        with (patch.dict(os.environ, {'JARVIS_MANAGEMENT_CRM_ORIGIN': 'http://127.0.0.1:18724@external.example'}),
              patch.object(api, 'build_opener') as opener,
              self.assertRaises(HTTPException) as error):
            api.transport('GET', 'Lead', 'fixture')
        self.assertEqual(503, error.exception.status_code)
        opener.assert_not_called()


@unittest.skipUnless(os.getenv('JARVIS_TEST_MANAGEMENT_ESPO') == '1', 'Requires the isolated local EspoCRM lab')
class EspoManagementTests(unittest.TestCase):
    def test_paired_clients_share_real_records_without_cross_team_access(self):
        from core.capabilities import business_center as lab

        local = Path.cwd() / 'var/business-crm'
        env = dict(line.split('=', 1) for line in (local / 'compose.env').read_text().splitlines())
        auth = 'Basic ' + base64.b64encode(('local-admin:' + env['JARVIS_ESPO_ADMIN_PASSWORD']).encode()).decode()
        tag = 'Management QA ' + uuid4().hex[:8]

        def admin(method, entity, body):
            return lab.request(method, entity, None, body, authorization=auth)

        def local_transport(method, path, key, body=None):
            try:
                return lab.request(method, path, key, body)
            except lab.CRMError as error:
                raise HTTPException(404 if error.status in (403, 404) else error.status, 'Local CRM rejected request.') from None

        access = {'create': 'yes', 'read': 'team', 'edit': 'team', 'delete': 'no', 'stream': 'no'}
        role = admin('POST', 'Role', {'name': tag, 'data': {entity: access for entity in
                     ('Account', 'Contact', 'Lead', 'Meeting', 'Task')}, 'assignmentPermission': 'team', 'userPermission': 'no'})
        profiles = {}
        for tenant in ('alpha', 'beta'):
            team = admin('POST', 'Team', {'name': tag + ' ' + tenant})['id']
            user = admin('POST', 'User', {'userName': tag.replace(' ', '-').lower() + '-' + tenant,
                         'lastName': tag, 'type': 'api', 'isActive': True, 'authMethod': 'ApiKey',
                         'teamsIds': [team], 'defaultTeamId': team, 'rolesIds': [role['id']]})
            profiles[tenant] = {'team': team, 'api_key': admin('GET', 'User/' + user['id'], None)['apiKey']}

        with TemporaryDirectory() as folder:
            root = Path(folder)
            settings = root / 'management.json'
            credentials = root / 'espocrm.json'
            devices = root / 'devices.json'
            settings.write_text(json.dumps({
                'businesses': {key: {'name': key} for key in profiles},
                'grants': {'phone': {'alpha': 'operator'}, 'desktop': {'alpha': 'viewer', 'beta': 'operator'}},
            }), encoding='utf-8')
            credentials.write_text(json.dumps(profiles), encoding='utf-8')
            devices.write_text(json.dumps({name: {'token_sha256': phone_pairing._token_hash(name + '-fixture')}
                                           for name in ('phone', 'desktop')}), encoding='utf-8')
            with (patch.dict(os.environ, {'JARVIS_MANAGEMENT_CONFIG': str(settings),
                                          'JARVIS_MANAGEMENT_CRM_PROFILES': str(credentials)}),
                  patch.object(phone_pairing, 'DEVICES_FILE', devices),
                  patch.object(api, 'transport', local_transport), TestClient(main.app) as client):
                phone, desktop = ({'Authorization': 'Bearer ' + name + '-fixture'} for name in ('phone', 'desktop'))
                base = '/api/v1/management/'
                def route(identity, branch='alpha'):
                    return base + identity + '/businesses/' + branch

                brand = client.post(route('phone') + '/brand', headers=phone, json={'name': tag})
                self.assertEqual(brand.status_code, 200, brand.text)
                logo = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrzsAAAAASUVORK5CYII='
                branded = client.post(route('phone') + '/brand', headers=phone, json={'name': tag + ' revised', 'logo': logo})
                self.assertEqual(branded.status_code, 200, branded.text)
                overview = client.get(base + 'desktop/businesses', headers=desktop).json()
                self.assertEqual(overview['businesses'][0]['name'], tag + ' revised')
                self.assertEqual(overview['businesses'][0]['logo'], logo)
                for kind, data in (
                    ('leads', {'status': 'New', 'email': 'qa-lead@example.test'}), ('clients', {'phone': '+12025550123'}),
                    ('meetings', {'date_start': '2027-01-05 11:00:00', 'date_end': '2027-01-05 11:30:00'}),
                    ('services', {'amount': 20}), ('quotes', {'amount': 75}),
                ):
                    with self.subTest(kind=kind):
                        name = tag + ' ' + kind
                        path = '/crm/' + kind
                        new = client.post(route('phone') + path, headers=phone, json={'name': name, **data})
                        self.assertEqual(new.status_code, 200, new.text)
                        ident = new.json()['id']
                        edit = client.post(route('phone') + path, headers=phone,
                                           json={'id': ident, 'name': name + ' revised', **data})
                        self.assertEqual(edit.status_code, 200, edit.text)
                        shared = client.get(route('desktop') + path, headers=desktop).json()['records']
                        self.assertIn(name + ' revised', {item['name'] for item in shared})
                        stored = next(item for item in shared if item['id'] == ident)
                        for field in ('email', 'phone'):
                            if field in data:
                                self.assertEqual(stored[field], data[field])
                        denied = client.post(route('desktop', 'beta') + path, headers=desktop,
                                             json={'id': ident, 'name': 'must not update', **data})
                        self.assertEqual(denied.status_code, 404, denied.text)
                self.assertEqual(client.post(route('desktop') + '/crm/leads', headers=desktop,
                                             json={'name': 'viewer cannot write'}).status_code, 403)
