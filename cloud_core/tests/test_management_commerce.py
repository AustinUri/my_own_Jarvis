from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cloud_core.app import main, management, phone_pairing
from cloud_core.app.management_marketplace import Scenario, calculate, ranked


class CommerceTests(unittest.TestCase):
    def test_marketplace_tax_currency_royalties_and_blocked_scope(self):
        case = Scenario(price='118', fx_to_ils=1, currency='ILS', monthly_units=10, platform_rate='.10',
                        platform_fixed=2, vat_in_price='.18', product_cost=30, fulfillment=5,
                        returns_reserve='.05', monthly_fixed=100, income_tax_reserve='.25', withholding='.10')
        values = calculate(case)['ils']
        self.assertEqual(values['vat_per_unit'], '18.00')
        self.assertEqual(values['contribution_per_unit'], '46.20')
        self.assertEqual(values['monthly_cash_after_reserves'], '171.50')
        royalty = calculate(Scenario(price=10, fx_to_ils='3.5', monthly_units=10, royalty_rate='.60', royalty_cost=3))
        self.assertEqual(royalty['ils']['contribution_per_unit'], '10.50')
        loss = calculate(Scenario(price=2, fx_to_ils=1, monthly_units=1, fulfillment=4, income_tax_reserve='.25'))
        self.assertEqual(loss['ils']['income_reserve'], '0.00')
        self.assertIsNone(loss['break_even_units'])
        choices = ranked()['opportunities']
        self.assertEqual([row['score'] for row in choices], sorted((row['score'] for row in choices), reverse=True))
        source_ids = self.request('/marketplace', device='viewer')['sources']
        self.assertTrue(all(source in source_ids for row in choices for source in row['sources']))
        selected = choices[0]
        payload = {'opportunity':selected['id'], 'scenario':selected['estimate']['scenario']}
        result = self.request('/marketplace',payload,device='viewer')
        saved = self.request('/records/research',result['research_draft'])
        self.assertIn('Scenario only',saved['notes'])
        self.assertTrue(saved['reference'].startswith('https://'))
        self.request('/records/research',result['research_draft'],device='viewer',expected=403)
        self.request('/marketplace',{**payload,'opportunity':'unknown'},expected=404)
        self.request('/marketplace',{**payload,'scenario':{**payload['scenario'],'price':'-1'}},expected=422)
        self.request('/marketplace',device='reviewer',expected=403)
        self.request('/marketplace',business='ordinary',expected=404)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.config = self.root / 'management.json'
        self.config.write_text(json.dumps({
            'businesses': {'alpha': {'name': 'Synthetic Alpha', 'synthetic': True},
                           'beta': {'name': 'Synthetic Beta', 'synthetic': True},
                           'ordinary': {'name': 'Other business'}},
            'grants': {'windows': {'alpha': 'operator', 'ordinary': 'operator'},
                       'samsung': {'alpha': 'approver'}, 'reviewer': {'beta': 'approver'},
                       'viewer': {'alpha': 'viewer'}},
        }), encoding='utf-8')
        devices = self.root / 'pairs.json'
        devices.write_text(json.dumps({identity: {'token_sha256': phone_pairing._token_hash(identity + '-fixture')}
                                       for identity in ('windows', 'samsung', 'reviewer', 'viewer')}), encoding='utf-8')
        env = patch.dict(os.environ, {'JARVIS_MANAGEMENT_CONFIG': str(self.config),
                                      'JARVIS_MANAGEMENT_COMMERCE': 'local-synthetic',
                                      'JARVIS_BOOTSTRAP_TOKEN': 'bootstrap-fixture'})
        self.addCleanup(env.stop)
        env.start()
        paired = patch.object(phone_pairing, 'DEVICES_FILE', devices)
        self.addCleanup(paired.stop)
        paired.start()
        self.http = TestClient(main.app, client=('127.0.0.1', 50001))
        self.addCleanup(self.http.close)

    def request(self, path='', payload=None, *, device='windows', business='alpha', expected=200, token=None):
        url = f'/api/v1/management/{device}/businesses/{business}/commerce' + path
        options = {'headers': {'Authorization': f"Bearer {token or (device + '-fixture')}"}}
        result = self.http.get(url, **options) if payload is None else self.http.post(url, json=payload, **options)
        self.assertEqual(result.status_code, expected, result.text)
        return result.json()

    def create(self, kind, name, *, links=None, stage='', amount=None, approve=True, **fields):
        record = self.request('/records/' + kind, {'name':name, 'links':links or {}, 'stage':stage,
                                                   'amount_minor':amount, **fields})
        if approve:
            return self.approve(record)
        return record

    def action(self, row, action, device='windows', **options):
        payload = {'action':action, 'version':row['version']}
        if 'stage' in options:
            payload['stage'] = options.pop('stage')
        return self.request('/actions/' + row['id'], payload, device=device, **options)

    def approve(self, row):
        return self.action(self.action(row, 'submit'), 'approve', 'samsung')

    def test_order_finance_rights_and_audit(self):
        supplier = self.create('supplier', 'Paper supplier')
        channel = self.create('channel', 'Synthetic storefront')
        project = self.create('project', 'Studio project', stage='brief')
        ip = self.create('ip', 'Original design', links={'project':project['id']}, reference='IP-001')
        contract = self.create('contract', 'Synthetic production terms', links={'supplier':supplier['id']},
                               reference='CONTRACT-001')
        license = self.create('license', 'Illustration permission', links={'ip':ip['id'],'contract':contract['id']},
                              reference='LICENSE-001', due='2099-01-01')
        asset = self.create('asset', 'Cover draft', links={'project':project['id'],'license':license['id']},
                            reference='QUALITY-001')
        self.create('compliance', 'Review attribution', links={'license':license['id']},
                    stage='open', reference='REVIEW-001', due='2099-01-01')
        product = self.create('product', 'Activity book', links={'supplier':supplier['id'],'asset':asset['id']})
        listing = self.create('listing','Private listing',links={'channel':channel['id'],'product':product['id']})
        order = self.create('order','Synthetic order',links={'listing':listing['id']})
        delivery = self.create('fulfillment','Delivery record',stage='planned',links={'order':order['id']})
        delivery = self.action(delivery, 'advance', stage='dispatched')
        self.assertEqual(self.action(delivery,'advance',stage='delivered')['stage'], 'delivered')
        returned = self.create('return','Synthetic return',stage='requested',links={'order':order['id']})
        returned = self.action(returned,'advance',stage='received')

        for stage, amount in (('revenue',10000),('expense',2000),('royalty',500),('fee',250)):
            self.create('financial',stage,stage=stage,amount=amount,links={'product':product['id'],'order':order['id']})
        refund = self.create('refund','Partial refund',amount=1500,links={'order':order['id'],'return':returned['id']})
        oversized = self.create('refund','Excess refund',amount=9000,
                                links={'order':order['id'],'return':returned['id']},approve=False)
        self.action(self.action(oversized,'submit'),'approve','samsung',expected=409)
        dashboard = self.request()
        self.assertFalse(dashboard['marketplace_enabled'])
        self.assertEqual(dashboard['mode'],'PRE_LAUNCH')
        self.assertEqual(dashboard['profitability'][0]['net'],5750)
        pending = [self.action(self.create('refund',f'Concurrent refund {i}',amount=5000,approve=False,
                                           links={'order':order['id'],'return':returned['id']}),'submit')
                   for i in range(2)]
        def review(row):
            url = f"/api/v1/management/samsung/businesses/alpha/commerce/actions/{row['id']}"
            return self.http.post(url, headers={'Authorization':'Bearer samsung-fixture'},
                                  json={'action':'approve','version':row['version']}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(review, pending)), [200, 409])
        self.assertEqual(self.request()['profitability'][0]['net'],750)
        history = self.request('/audit/' + refund['id'], device='viewer')['events']
        self.assertEqual([event['action'] for event in history], ['approve','submit','created'])
        self.assertNotIn('notes',history[0])
        with TestClient(main.app, client=('127.0.0.1', 50002)) as second_device:
            response = second_device.get('/api/v1/management/samsung/businesses/alpha/commerce/records/order',
                                         headers={'Authorization':'Bearer samsung-fixture'})
            self.assertEqual(response.json()['records'][0]['id'],order['id'])

    def test_roles_scope_search_and_stale_revision(self):
        payload = {'name':'Alphabet catalog','request_id':'a'*32}
        draft = self.request('/records/product',payload)
        self.assertEqual(self.request('/records/product',payload)['id'],draft['id'])
        self.request('/records/product',{**payload,'name':'Conflicting replay'},expected=409)
        self.create('product','Other record',approve=False)
        self.assertEqual(len(self.request('/records/product?q=alphabet&state=draft')['records']),1)
        self.request('/records/product',{'name':'Denied'},device='viewer',expected=403)
        self.request('/records/product',{'id':draft['id'],'name':'Stale','version':2},expected=409)
        self.request('/records/product',{'name':'Invalid','amount_minor':True},expected=422)
        self.request('/records/product',{'name':'Unauthorized','links':{'owner':'beta'}},expected=422)
        self.request('/audit/'+draft['id'],device='reviewer',business='beta',expected=404)
        self.request('/records/listing',{'name':'Cross-team','links':{'channel':draft['id'],'product':draft['id']}},
                     device='reviewer',business='beta',expected=404)
        self.request('/records/product',device='reviewer',business='alpha',expected=403)
        self.request(expected=401,token='bootstrap-fixture')
        self.request(business='ordinary',expected=404)
        with patch.dict(os.environ, {'JARVIS_MANAGEMENT_COMMERCE':'disabled'}):
            self.request(expected=404)
        with TestClient(main.app, client=('192.0.2.2', 50009)) as nonlocal_client:
            self.assertEqual(nonlocal_client.get('/api/v1/management/windows/businesses/alpha/commerce',
                headers={'Authorization':'Bearer windows-fixture'}).status_code,404)

        operator_submission = self.action(draft,'submit')
        self.action(operator_submission,'approve',expected=403)
        rejected = self.action(operator_submission,'reject','samsung')
        revised = self.request('/records/product',{'name':'Corrected','id':draft['id'],'version':rejected['version']})
        approval_submission = self.action(revised,'submit','samsung')
        self.action(approval_submission,'approve','samsung',expected=403)
        self.action(revised,'submit',expected=409)
        self.assertEqual(self.request('/records/product?state=pending')['records'][0]['id'], draft['id'])

    @unittest.skipUnless(os.getenv('JARVIS_TEST_MANAGEMENT_ESPO') == '1', 'Requires private local EspoCRM')
    def test_live_crm_lead_can_advance_sales_opportunity(self):
        from core.capabilities import business_center
        repo = Path(__file__).resolve().parents[2]
        profile = business_center._profile(repo,'alpha')
        other = business_center._profile(repo,'beta')
        admin_path = repo / 'var/business-crm/profiles.json'
        with patch.dict(os.environ, {'JARVIS_MANAGEMENT_CRM_ORIGIN':'local-docker',
                                     'JARVIS_MANAGEMENT_CRM_PROFILES':str(admin_path)}):
            lead = business_center.request('POST','Lead',profile['api_key'],
                {'lastName':'Synthetic Commerce QA', 'status':'New','teamsIds':[profile['team']]},distinct_inquiry=True)
            other_lead = business_center.request('POST','Lead',other['api_key'],
                {'lastName':'Synthetic Commerce QA Beta','status':'New','teamsIds':[other['team']]},distinct_inquiry=True)
            self.request('/records/opportunity',{'name':'Invalid link','stage':'qualified','links':{'lead':other_lead['id']}},
                         expected=404)
            research = self.create('research','Synthetic competitor study',reference='RESEARCH-QA')
            opportunity = self.create('opportunity','Synthetic website proposal',stage='qualified',
                                      links={'lead':lead['id'],'research':research['id']})
            result = self.action(opportunity,'advance',stage='proposal')
            self.assertEqual(result['stage'],'proposal')
            self.assertEqual(result['links']['lead'],lead['id'])
