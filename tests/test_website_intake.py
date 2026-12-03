from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from core.capabilities import business_center, website_intake


ROOT = Path(__file__).resolve().parents[1]
CATALOG = {'website': {'en': 'Website care', 'he': 'תחזוקת אתר', 'one_time': 200, 'monthly': 30},
           'forms': {'en': 'Lead intake', 'he': 'קליטת פניות', 'one_time': 100, 'monthly': 15}}


class WebsiteIntakeTests(unittest.TestCase):
    def test_validation_and_global_rate_budget(self):
        valid = dict(name='Local Visitor', email='local@example.test', message='A local inquiry',
                     consent='yes', infrastructure='client-owned', language='en', service=['website', 'CUSTOM'])
        parse = lambda data: website_intake.parse(urlencode(data, doseq=True).encode(), CATALOG)
        self.assertEqual(parse(valid)['service'], ['website', 'CUSTOM'])
        for change in ({'email': 'bad@-example.test'}, {'consent': 'no'}, {'service': ['website', 'website']},
                       {'service': ['missing']}, {'tenant': 'beta'}, {'infrastructure': 'other'},
                       {'name': 'Test\x00'}, {'message': 'a' * 1001}):
            with self.subTest(change=next(iter(change))), self.assertRaises(ValueError):
                parse({**valid, **change})
        with self.assertRaisesRegex(ValueError, 'Invalid form encoding'):
            website_intake.parse(b'bogus%z9', CATALOG)
        limiter = website_intake.RateLimit()
        for count in range(12):
            self.assertTrue(limiter.allow('site-' + str(count)))
        self.assertFalse(limiter.allow('another-site'))

    @unittest.skipUnless(os.environ.get('JARVIS_TEST_WEBSITE_INTAKE'), 'Requires existing Website Factory previews, EspoCRM and Chrome')
    def test_live_visitor_to_crm(self):
        import uvicorn
        from core.capabilities.browser_runtime import resolve_browser
        from core.config import AppConfig
        from workspace.server import WorkspaceServer

        alpha, beta = os.environ['JARVIS_TEST_WEBSITE_INTAKE'].split(',')
        bindings = ROOT / 'var/business-crm/websites.json'
        settings = json.dumps({'currency': 'ILS', 'catalog': CATALOG,
                               'sites': {alpha: {'tenant': 'alpha', 'modules': ['website', 'forms']},
                                         beta: {'tenant': 'beta', 'modules': ['forms']}}}, ensure_ascii=False)
        with bindings.open('x', encoding='utf-8') as file:
            file.write(settings)

        def cleanup_bindings():
            if bindings.read_text(encoding='utf-8') == settings:
                bindings.unlink()

        self.addCleanup(cleanup_bindings)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        server = WorkspaceServer(ROOT, AppConfig(), lambda _: None, lambda: {}, port=port)
        web = uvicorn.Server(uvicorn.Config(server.app, host='127.0.0.1', port=port, log_level='warning'))
        worker = threading.Thread(target=web.run, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 5)
        self.addCleanup(setattr, web, 'should_exit', True)
        for _ in range(150):
            if web.started:
                break
            time.sleep(.05)
        else:
            self.fail('Local dashboard did not start.')

        run = uuid4().hex[:8]
        screenshots = ROOT / 'var/business-crm' / f'website-acceptance-{run}'
        screenshots.mkdir()
        email = f'visitor-{run}@example.test'
        beta_email = f'other-{run}@example.test'
        cli = [resolve_browser(), '--session', 'jarvis-inquiry-' + run, '--allowed-domains', '127.0.0.1']
        chrome = Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'Google/Chrome/Application/chrome.exe'
        if chrome.is_file():
            cli += ['--executable-path', str(chrome)]

        def browser(*args):
            result = subprocess.run([*cli, *args], capture_output=True, text=True, encoding='utf-8', timeout=25)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout.strip()

        self.addCleanup(browser, 'close')
        site_path = f'/skill-artifacts/{alpha}/site/'
        browser('open', server.origin + site_path + 'index.html')
        browser('wait', '[lang=he] #website-inquiry')
        browser('open', server.origin + site_path + 'alternate/index.html')
        browser('wait', '--text', 'Contact form')
        browser('set', 'viewport', '1440', '900')
        browser('screenshot', str(screenshots / 'alpha-en-form.png'), '--full')
        browser('fill', '#website-inquiry [name=name]', 'Local Test Visitor')
        browser('fill', '#website-inquiry [name=email]', email)
        browser('fill', '#website-inquiry [name=message]', 'Fixture inquiry for a custom local estimate.')
        for value in ('website', 'forms', 'CUSTOM'):
            browser('check', f'#website-inquiry [value={value}]')
        browser('select', '#website-inquiry [name=infrastructure]', 'client-owned')
        browser('check', '#website-inquiry [name=consent]')
        browser('click', '#website-inquiry button')
        browser('wait', '--url', '**/website-inquiry/*')
        confirmation = browser('get', 'text', 'body')
        self.assertIn('Your inquiry was received.', confirmation[-300:])
        self.assertNotIn(email, confirmation)

        valid = dict(name='Local Other Visitor', email=beta_email, message='Fixture inquiry for a catalog estimate.',
                     consent='yes', infrastructure='managed', language='he', service='forms')
        browser('open', server.origin + f'/skill-artifacts/{beta}/site/index.html')
        browser('wait', '[lang=he] #website-inquiry')
        browser('set', 'viewport', '390', '844')
        browser('screenshot', str(screenshots / 'beta-he-form.png'), '--full')
        for name in ('name', 'email', 'message'):
            browser('fill', f'#website-inquiry [name={name}]', valid[name])
        browser('check', '#website-inquiry [value=forms]')
        browser('select', '#website-inquiry [name=infrastructure]', 'managed')
        browser('check', '#website-inquiry [name=consent]')
        browser('click', '#website-inquiry button')
        browser('wait', '--url', '**/website-inquiry/*')
        self.assertIn('הפנייה התקבלה.', browser('get', 'text', 'body'))

        def post(site, data, origin=None, content_type='application/x-www-form-urlencoded'):
            request = Request(server.origin + f'/website-inquiry/{site}', data=data,
                              headers={'Origin': server.origin if origin is None else origin, 'Content-Type': content_type})
            try:
                with urlopen(request, timeout=20) as response:
                    return response.status, response.headers.get('Retry-After')
            except HTTPError as error:
                with error:
                    return error.code, error.headers.get('Retry-After')

        payload = urlencode(valid).encode()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(lambda _: post(beta, payload)[0], range(2))), [200, 200])
        self.assertEqual(post(beta, urlencode({**valid, 'service': 'website'}).encode())[0], 400)
        unavailable_email = f'offline-{run}@example.test'
        with patch.object(business_center, 'CONTAINER', 'jarvis-website-crm-offline-' + run):
            self.assertEqual(post(beta, urlencode({**valid, 'email': unavailable_email}).encode())[0], 503)
        self.assertEqual(post(alpha, payload, origin='http://127.0.0.1:1')[0], 403)
        self.assertEqual(post('20000101-000000-00000000', payload)[0], 404)
        self.assertEqual(post(alpha, payload, content_type='application/json')[0], 415)
        self.assertEqual(post(alpha, b'a' * 4100)[0], 413)
        for change in ({'email': 'invalid'}, {'email': f'blocked-{run}@example.com'}, {'tenant': 'beta'}):
            self.assertEqual(post(alpha, urlencode({**valid, **change}).encode())[0], 400)
        self.assertEqual(post(alpha, payload), (429, '60'))
        with self.assertRaises(HTTPError) as read_denied:
            urlopen(server.origin + f'/website-inquiry/{alpha}', timeout=10)
        with read_denied.exception as error:
            self.assertEqual(error.code, 405)

        alpha_profile, beta_profile = (business_center._profile(ROOT, scope) for scope in ('alpha', 'beta'))

        def lead(profile, address):
            rows = business_center.request('GET', business_center._query('Lead', ('equals', 'emailAddress', address)),
                                           profile['api_key'])['list']
            self.assertEqual(len(rows), 1)
            return business_center.request('GET', 'Lead/' + rows[0]['id'], profile['api_key'])

        checks = []
        for tenant, profile, other, address, site, quote_type, one_time, monthly, owner in (
                ('alpha', alpha_profile, beta_profile, email, alpha, 'CUSTOM', 300, 45, 'client-owned'),
                ('beta', beta_profile, alpha_profile, beta_email, beta, 'catalog', 100, 15, 'managed')):
            record = lead(profile, address)
            self.assertEqual(record['teamsIds'], [profile['team']])
            self.assertEqual(business_center._contact_run(record), site)
            quote = json.loads(next(line.removeprefix('Quote request: ') for line in record['description'].splitlines()
                                    if line.startswith('Quote request: ')))
            self.assertEqual((quote['type'], quote['listed_one_time'], quote['listed_monthly'], quote['infrastructure']),
                             (quote_type, one_time, monthly, owner))
            with self.assertRaises(business_center.CRMError) as denied:
                business_center.request('GET', 'Lead/' + record['id'], other['api_key'])
            self.assertEqual(denied.exception.status, 403)
            with self.assertRaises(business_center.CRMError) as denied_write:
                business_center.request('PUT', 'Lead/' + record['id'], other['api_key'], {'lastName': 'Denied edit'})
            self.assertEqual(denied_write.exception.status, 403)
            with self.assertRaises(business_center.CRMError) as unauthenticated:
                business_center.request('GET', 'Lead/' + record['id'], None)
            self.assertEqual(unauthenticated.exception.status, 401)
            with closing(sqlite3.connect(ROOT / 'var/business-crm/website-events.sqlite3')) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM confirmed_inquiries WHERE tenant=? AND site=? AND lead_id=?',
                                            (tenant, site, record['id'])).fetchone(), (1,))
            checks.append({'site': site, 'quote_type': quote_type, 'one_time': one_time, 'monthly': monthly,
                           'infrastructure': owner, 'cross_team_read': 403, 'cross_team_write': 403})
        with TemporaryDirectory(dir=ROOT / 'var') as folder:
            result = business_center.run(ROOT, Path(folder), 'Open Business Center for alpha')
            board = result.read_text(encoding='utf-8')
            self.assertIn('"source": "website"', board)
            self.assertNotIn(email, board)
            self.assertNotIn(beta_email, board)
        evidence = ROOT / 'var/business-crm' / f'website-acceptance-{run}.json'
        evidence.write_text(json.dumps({'browser_submissions': {'alpha_en': 'confirmation', 'beta_he': 'confirmation'},
                                        'confirmed_conversions_per_lead': 1, 'concurrent_replay_statuses': [200, 200],
                                        'unavailable_transport': 503, 'unauthenticated_crm_record': 401, 'checks': checks,
                                        'origin': 403, 'unbound_site': 404, 'content_type': 415, 'oversize': 413,
                                        'validation': 400, 'rate_limit': 429, 'visitor_read': 405,
                                        'public_response_contains_pii': False,
                                        'screenshots': [path.relative_to(ROOT).as_posix() for path in screenshots.glob('*.png')]},
                                       indent=2), encoding='utf-8')
        print(f'Website intake acceptance: {evidence}')
