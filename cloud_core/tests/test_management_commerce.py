from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient

from cloud_core.app import main, management, marketplace_discovery as discovery, marketplace_listing, phone_pairing
from cloud_core.app.management_marketplace import Scenario, calculate, ranked


class CommerceTests(unittest.TestCase):
    def test_profit_optimization_uses_existing_reserves_and_cost_sensitivity(self):
        scenario = Scenario(price=20, fx_to_ils=1, currency='ILS', monthly_units=10,
                            product_cost=5, fulfillment=2, advertising_per_sale=1,
                            platform_rate='.1', returns_reserve='.1', monthly_fixed=20)
        result = calculate(scenario)['optimization']
        self.assertEqual(result['break_even_price'], '12.50')
        self.assertEqual(result['minimum_profitable_price'], '12.51')
        self.assertEqual(result['sensitivity']['platform_rate']['monthly_cash_change'], '-2.00')
        self.assertEqual(result['sensitivity']['returns_reserve']['monthly_cash_change'], '-2.00')
        self.assertEqual(result['sensitivity']['fulfillment']['monthly_cash_change'], '-10.00')
        self.assertEqual(result['sensitivity']['advertising_per_sale']['monthly_cash_change'], '-10.00')
        price = calculate(scenario.model_copy(update={'income_tax_reserve': Decimal('.25'),
                                                      'withholding': Decimal('.10')}))['optimization']
        self.assertEqual(price['break_even_price'], '15.00')
        self.assertEqual(price['minimum_profitable_price'], '15.01')
        impossible = calculate(scenario.model_copy(update={'returns_reserve': Decimal(1)}))['optimization']
        self.assertIsNone(impossible['break_even_price'])
        self.assertIn('discontinuing', impossible['advisory'][-1])
    def test_listing_factory_three_synthetic_products_five_channels(self):
        from PIL import Image

        def local_asset(name, filename, raw, scope=('export', 'commercial')):
            draft = self.create('asset', name, links={'project': project['id'], 'license': license['id']}, approve=False)
            folder = 'alpha-' + draft['id']
            path = self.root.resolve() / 'var' / 'media-inbox' / folder
            path.mkdir(parents=True)
            (path / filename).write_bytes(raw)
            (path / 'rights.json').write_text(json.dumps({'assets': [
                {'file': filename, 'authorization': 'owned', 'scope': list(scope), 'credit': 'Synthetic fixture',
                 'evidence': 'Synthetic fixture rights receipt', 'sha256': sha256(raw).hexdigest()},
            ]}), encoding='utf-8')
            updated = self.request('/records/asset', {'id': draft['id'], 'version': draft['version'], 'name': name,
                'reference': f'media:{folder}:{filename}', 'links': draft['links']})
            return self.approve(updated), path / filename

        project = self.create('project', 'Synthetic creative project', stage='review')
        ip = self.create('ip', 'Synthetic original material', reference='SYNTH-IP-001')
        license = self.create('license', 'Commercial export test', reference='SYNTH-LICENSE-001', links={'ip': ip['id']})
        books = self.create('product', 'Night Orchard Field Notes')
        digital = self.create('product', 'Balcony Garden Planner')
        supplier = self.create('supplier', 'Synthetic Stationery Supply', reference='SYNTH-SUPPLIER-001')
        goods = self.create('product', 'Steel Desk Organizer', links={'supplier': supplier['id']})
        agreement = self.create('contract', 'Synthetic Wholesale Terms', reference='SYNTH-WHOLESALE-001',
                                links={'supplier': supplier['id'], 'product': goods['id']})
        research = self.create('research', 'Broad competition notes', reference='https://www.ebay.com/', approve=False)
        image = BytesIO()
        Image.new('RGB', (1200, 1600), (32, 67, 44)).save(image, format='PNG')
        pdf = BytesIO()
        Image.new('RGB', (500, 700), 'white').save(pdf, format='PDF')
        cover, _ = local_asset('Original cover', 'cover.png', image.getvalue())
        download, _ = local_asset('Original planner', 'planner.pdf', pdf.getvalue())
        photo, photo_path = local_asset('Approved product photo', 'product.png', image.getvalue())
        book, _ = local_asset('Print manuscript', 'book.pdf', pdf.getvalue())
        wrap, _ = local_asset('Print wrap cover', 'wrap.pdf', pdf.getvalue())

        specs = [
            ('amazon-kdp', books, 'paperback', 'original', [('manuscript', book), ('cover', wrap)]),
            ('etsy', digital, 'digital', 'original', [('download', download), ('image', cover)]),
            ('gumroad', digital, 'digital', 'original', [('download', download), ('cover', cover)]),
            ('amazon-seller', goods, 'physical', 'wholesale', [('image', photo)]),
            ('ebay', goods, 'physical', 'wholesale', [('image', photo)]),
        ]
        with (patch.object(marketplace_listing, 'ROOT', self.root.resolve()),
              patch.object(marketplace_listing, 'REVIEWED', date.today())):
            for index, (platform, product, format_name, source, files) in enumerate(specs, 1):
                with self.subTest(platform=platform):
                    channel = self.create('channel', platform, reference='marketplace:' + platform)
                    brief = {
                        'request_id': f'{index:032x}', 'platform': platform, 'product': product['id'],
                        'channel': channel['id'], 'commercial_license': license['id'], 'research': research['id'],
                        'supplier_contract': agreement['id'] if source == 'wholesale' else None,
                        'format': format_name, 'source': source, 'category': 'Synthetic category',
                        'summary': product['name'] + ' is a synthetic item for offline listing validation.',
                        'specifications': ['Synthetic fixture only'], 'keyword_seeds': ['desk storage', 'garden planning'],
                        'creator_or_brand': 'Fixture Studio', 'sku': 'SKU-001', 'condition': 'new',
                        'ai_generated': ['images'] if platform in {'etsy', 'amazon-kdp'} else [],
                        'facts_and_rights_reviewed': True,
                        'assets': [{'role': role, 'record': asset['id']} for role, asset in files],
                        'scenario': {'price': '25', 'fx_to_ils': '3.5', 'monthly_units': 10, 'product_cost': '4',
                                     'royalty_rate': '.60' if platform == 'amazon-kdp' else None},
                    }
                    if platform == 'ebay':
                        self.request('/listing-factory', {**brief, 'supplier_contract': None}, expected=422)
                    if platform == 'gumroad':
                        incomplete = self.request('/listing-factory', {**brief, 'request_id': 'a'*32, 'assets': []})
                        self.assertEqual(incomplete['listing']['quality']['missing_assets'], ['cover', 'download'])
                        review = self.action(incomplete['record'], 'submit')
                        self.action(review, 'approve', device='samsung', expected=409)
                        own = self.request('/listing-factory', {**brief, 'request_id': 'b'*32}, device='samsung')
                        review = self.action(own['record'], 'submit')
                        self.action(review, 'approve', device='samsung', expected=403)
                    prepared = self.request('/listing-factory', brief)
                    created = prepared['record']
                    self.assertEqual(created['state'], 'draft')
                    self.assertEqual(self.request('/listing-factory', brief)['record']['id'], created['id'])
                    self.request('/listing-factory', {**brief, 'summary': 'A changed synthetic test description.'}, expected=409)
                    self.request('/listing-factory', brief, device='viewer', expected=403)
                    self.request('/listing-factory/' + created['id'], device='reviewer', business='beta', expected=404)
                    self.assertIn(created['id'], [row['id'] for row in self.request('/records/listing')['records']
                                                 if row['listing_factory']])
                    endpoint = '/listing-factory/' + created['id'] + '/export'
                    self.request(endpoint, expected=409)
                    pending = self.action(created, 'submit', device='samsung')
                    self.action(pending, 'approve', device='samsung', expected=403)
                    # A different enrolled approver is required. Resubmit an identical scenario as Windows.
                    rejected = self.action(pending, 'reject', device='second-reviewer')
                    self.assertEqual(rejected['state'], 'rejected')
                    brief['request_id'] = f'{index+10:032x}'
                    created = self.request('/listing-factory', brief)['record']
                    approved = self.approve(created)
                    self.assertEqual(approved['state'], 'approved')
                    endpoint = '/listing-factory/' + created['id'] + '/export'
                    self.request(endpoint, device='viewer', expected=403)
                    url = '/api/v1/management/windows/businesses/alpha/commerce' + endpoint
                    headers = {'Authorization': 'Bearer windows-fixture'}
                    result = self.http.get(url, headers=headers)
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual(result.headers['Content-Type'], 'application/zip')
                    self.assertEqual(self.request('/audit/' + created['id'])['events'][0]['action'], 'listing-export')
                    with ZipFile(BytesIO(result.content)) as package:
                        self.assertIsNone(package.testzip())
                        payload = json.loads(package.read('listing.json'))
                        self.assertEqual(payload['status'], 'export-ready')
                        self.assertFalse(payload['publication_authorized'])
                        self.assertEqual(payload['platform'], platform)
                        self.assertGreater(len(package.namelist()), 3)
                        self.assertTrue(all(sha256(package.read('assets/' + a['filename'])).hexdigest() == a['sha256']
                                            for a in payload['assets']))
                        if platform == 'etsy':
                            self.assertIn('AI disclosure', payload['description'])
                        if platform == 'amazon-kdp':
                            self.assertTrue(payload['ai']['kdp_disclose_generated_content'])
                            self.assertEqual(payload['title'], books['name'])
            photo_path.write_bytes(b'changed asset')
            self.request(endpoint, expected=409)

    def test_listing_rejects_unsafe_download_archive(self):
        for filename in ('../notice.txt', 'setup.exe', 'nested/readme.txt'):
            output = BytesIO()
            with ZipFile(output, 'w') as archive:
                archive.writestr(filename, 'synthetic fixture')
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                marketplace_listing.review_archive(output.getvalue(), ebook=False)

    def test_marketplace_discovery_sources_rank_and_tenant_draft(self):
        now = datetime.now(timezone.utc)
        oldest = now.date() - timedelta(days=60)
        recent = now.date() - timedelta(days=2)
        scenario = {'price': '27.50', 'currency': 'USD', 'fx_to_ils': '3.60',
                    'monthly_units': 15, 'product_cost': '8', 'fulfillment': '5', 'upfront': '80'}
        payload = {
            'query': 'Orienteering', 'pod_format': 'tote bag',
            'offers': [{'model': 'pod', 'channel': 'etsy', 'scenario': scenario},
                       {'model': 'digital', 'channel': 'gumroad', 'scenario': {**scenario, 'product_cost': '0'}}],
            'observations': [{'channel': 'etsy', 'url': 'https://www.etsy.com/listing/10?private=fixture',
                              'observed_on': oldest.isoformat(), 'metric': 'reported-sales-30d', 'count': 90}],
            'suppliers': [{'name': 'Example supplier', 'catalog': 'https://supplier.example/catalog',
                           'product': 'Example product', 'reviewed_on': recent.isoformat(), 'unit_quote': '6.00'}],
        }
        def public_source(url, maximum, headers=None):
            if url.startswith(discovery.WIKI):
                return {'items': [{'timestamp': f'{recent-timedelta(days=index):%Y%m%d}00', 'views': 101}
                                  for index in range(30)]}
            if url.startswith(discovery.BOOKS):
                return {'numFound': 1, 'docs': [{'title': 'Fixture book', 'key': '/works/OL123W'}]}
            if url.startswith(discovery.APPLE_BOOKS):
                return {'results': [{'kind': 'ebook', 'trackName': 'Orienteering for Beginners',
                                     'trackViewUrl': 'https://books.apple.com/us/book/id100',
                                     'price': 2.99, 'currency': 'USD'}]}
            if url == discovery.PRINTFUL:
                return {'result': [{'id': 999, 'title': 'Canvas tote bag', 'type_name': 'Bags'}]}
            if url == discovery.PRINTFUL + '/999':
                return {'result': {'product': {'id': 999, 'title': 'Canvas tote bag', 'currency': 'USD'},
                                   'variants': [{'in_stock': True, 'price': '12.00'}]}}
            self.fail('Unexpected outbound request: ' + url)

        self.addCleanup(discovery.printful_catalog.cache_clear)
        self.addCleanup(discovery.book_response.cache_clear)
        self.addCleanup(discovery.apple_catalog.cache_clear)
        with (patch.object(discovery, 'read', side_effect=public_source),
              patch.dict(os.environ, {'JARVIS_EBAY_PUBLIC_BROWSE_TOKEN': ''})):
            result = self.request('/marketplace/discover', payload, device='viewer')
            self.request('/marketplace/discover', payload, device='reviewer', expected=403)
            self.request('/marketplace/discover', payload, business='ordinary', expected=404)
            self.request('/marketplace/discover', {**payload, 'offers': payload['offers'][:1]*2}, expected=422)
            forged = {**payload, 'observations': [{**payload['observations'][0], 'url': 'https://www.etsy.com.evil.example/'}]}
            self.request('/marketplace/discover', forged, expected=422)
        self.assertEqual(result['mode'], 'PRE_LAUNCH')
        self.assertEqual(result['evidence']['topic']['views_30d'], 3030)
        self.assertEqual(result['evidence']['pod']['base_price_min'], '12.00')
        self.assertEqual(result['evidence']['apple_books']['sample_count'], 1)
        self.assertEqual(result['evidence']['ebay']['status'], 'not-configured')
        self.assertEqual(result['opportunities'][0]['channel'], 'gumroad')
        pod = next(row for row in result['opportunities'] if row['channel'] == 'etsy' and row['model'] == 'pod')
        self.assertIsNone(pod['reported_sales_30d'])
        self.assertIn('below', pod['financial_warning'])
        self.assertNotIn('private=fixture', json.dumps(result))
        self.assertNotIn('verified-catalog', result['supplier_leads'][0]['confidence'])
        saved = self.request('/records/research', pod['research_draft'])
        self.assertEqual(saved['state'], 'draft')
        self.request('/records/research', pod['research_draft'], device='viewer', expected=403)
        self.assertEqual(self.request('/records/research', business='beta', device='reviewer')['records'], [])

    def test_marketplace_discovery_never_invents_missing_metrics_or_costs(self):
        with (patch.object(discovery, 'read', side_effect=TimeoutError()),
              patch.dict(os.environ, {'JARVIS_EBAY_PUBLIC_BROWSE_TOKEN': ''})):
            result = self.request('/marketplace/discover', {'query': 'Fermentation', 'pod_format': 'Notebook'})
        self.assertEqual(result['evidence']['topic']['status'], 'unavailable')
        self.assertEqual(result['evidence']['pod']['status'], 'unavailable')
        self.assertTrue(all(item['score'] is None and item['competition'] is None
                            and item['reported_sales_30d'] is None for item in result['opportunities']))

    def test_ebay_asking_prices_are_never_reported_as_sales(self):
        now = datetime.now(timezone.utc)
        with patch.object(discovery, 'read', return_value={'total': 51, 'itemSummaries': [
            {'itemWebUrl': 'https://www.ebay.com/itm/12?tracking=fixture',
             'title': 'Fixture listing', 'price': {'value': '21.00', 'currency': 'USD'}},
            {'itemWebUrl': 'https://example.org/path', 'title': 'Wrong host'},
        ]}) as fetch:
            listings = discovery.ebay('Gardening gloves', 'fixture-browse', now)
        self.assertEqual(listings['count'], 51)
        self.assertEqual(len(listings['listings']), 1)
        self.assertEqual(listings['listings'][0]['url'], 'https://www.ebay.com/itm/12')
        self.assertNotIn('fixture-browse', json.dumps(listings))
        self.assertNotIn('sold_units', listings)
        self.assertTrue(fetch.call_args.args[0].startswith(discovery.EBAY))
        self.assertEqual(fetch.call_args.args[2]['Authorization'], 'Bearer fixture-browse')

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
                       'second-reviewer': {'alpha': 'approver'},
                       'viewer': {'alpha': 'viewer'}},
        }), encoding='utf-8')
        devices = self.root / 'pairs.json'
        devices.write_text(json.dumps({identity: {'token_sha256': phone_pairing._token_hash(identity + '-fixture')}
                                       for identity in ('windows', 'samsung', 'reviewer', 'second-reviewer', 'viewer')}), encoding='utf-8')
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
