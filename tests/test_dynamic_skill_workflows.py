import json
import os
import socket
import subprocess
import threading
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

from core.capabilities import activator, orchestration, skill_composer
from core.capabilities.router import workstation_workflow
from core.capabilities.workflows import runtime_plan


ROOT = Path(__file__).resolve().parents[1]


class WorkflowTests(unittest.TestCase):
    def test_request_selects_different_design_context_and_order(self):
        direction = workstation_workflow('Build a Hebrew mobile website for Elias Motors')
        plan = runtime_plan(direction, 'Hebrew mobile')
        self.assertEqual([step.name for step in plan], ['facts', 'design', 'images', 'build', 'verify'])
        self.assertIn('anti-slop/antislop-layoutmobile', plan[1].instructions)
        self.assertNotIn('anti-slop/antislop-layoutmobile', runtime_plan(direction, '')[1].instructions)
        self.assertEqual(plan[-1].needs, ('build',))
        self.assertIsNone(workstation_workflow('What is a good website?'))
        self.assertIsNone(workstation_workflow('Call Mum'))
        reel = runtime_plan(workstation_workflow('Create a vertical reel'), 'illustrated draft')
        self.assertEqual([step.name for step in reel],
                         ['script', 'visuals', 'narration', 'captions', 'render', 'verify'])

    def test_harvest_metadata_is_data_only_and_namespaced(self):
        catalog = skill_composer.classify_harvest()
        if not activator.INDEX.is_file():
            self.skipTest('The third-party harvest is an optional local cache')
        self.assertEqual(len({skill['id'] for skill in catalog}), len(catalog))
        seo = {skill['id'] for skill in catalog if skill['id'].endswith('/seo-audit')}
        self.assertIn('marketing-skills/seo-audit', seo)
        self.assertIn('seo-audit/seo-audit', seo)
        self.assertTrue(all(not skill['automatic_execution'] and skill['tasks'] for skill in catalog))

    def test_windows_activation_retries_transient_rename(self):
        error = PermissionError('locked staged directory')
        error.winerror = 5
        source = Mock()
        source.rename.side_effect = [error, None]
        target = Mock()
        target.exists.return_value = False
        with patch.object(activator.time, 'sleep'):
            activator._rename_skill(source, target)
        self.assertEqual(source.rename.call_count, 2)


@unittest.skipUnless(os.environ.get('JARVIS_TEST_SKILL_WORKSTATION') == '1', 'Requires local Chrome, npm, Piper and Qwen')
class LiveWorkstationTests(unittest.TestCase):
    def test_dashboard_requests_return_real_artifacts_and_traces(self):
        import uvicorn
        from PySide6.QtCore import QCoreApplication
        from core.capabilities.browser_runtime import resolve_browser
        from core.config import AppConfig
        from core.orchestrator import Orchestrator
        from workspace.bridge import WorkspaceBridge
        from workspace.server import WorkspaceServer

        app = QCoreApplication.instance() or QCoreApplication([])
        config = AppConfig()
        config.assistant_enabled, config.wake_word_enabled, config.voice_enabled = True, False, False
        agent = Orchestrator(ROOT, config)
        self.addCleanup(agent.shutdown)
        with socket.socket() as local:
            local.bind(('127.0.0.1', 0))
            port = local.getsockname()[1]
        responses = []
        server = WorkspaceServer(ROOT, config, lambda payload: bridge.submit_text.emit(payload['payload']['text'])
                                 if payload.get('action') == 'submit_text' else None,
                                 lambda: {'skillActivity': orchestration.activity_snapshot(ROOT, include_catalog=True)}, port=port)
        bridge = WorkspaceBridge(agent, config, ROOT / 'var' / 'unused-workflow-test-config.json', server.publish)
        agent.skill_activity_ready.connect(lambda event: server.publish('skill_activity', event))
        agent.response_ready.connect(lambda text, language: responses.append(text))
        agent.response_ready.connect(lambda text, language: server.publish('response', {'text': text, 'language': language}))
        web = uvicorn.Server(uvicorn.Config(server.app, host='127.0.0.1', port=port, log_level='warning'))
        thread = threading.Thread(target=web.run, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(setattr, web, 'should_exit', True)
        cli = [resolve_browser(), '--session', 'jarvis-live-' + uuid.uuid4().hex[:10],
               '--allowed-domains', '127.0.0.1']
        chrome = Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'Google/Chrome/Application/chrome.exe'
        if chrome.is_file():
            cli += ['--executable-path', str(chrome)]

        def browser(*args):
            result = subprocess.run([*cli, *args], capture_output=True, text=True,
                                    encoding='utf-8', timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            return result.stdout.strip()

        self.addCleanup(browser, 'close')

        def until(predicate, timeout=12):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                app.processEvents()
                if predicate():
                    return
                time.sleep(.02)
            self.fail('The workstation did not return the expected event.')

        until(lambda: web.started)
        if os.environ.get('JARVIS_TEST_UNIFIED_UI') == '1':
            self.verify_unified_workspace(browser, until, responses, server.origin)
            return
        browser('open', server.origin + '/?mode=command')
        browser('wait', '.composer input')
        if source := os.environ.get('JARVIS_TEST_BUSINESS_CENTER'):
            from datetime import datetime, timedelta, timezone
            from core.capabilities.business_center import CRMError, _profile, request

            browser('wait', '--text', 'CORE LINKED')
            browser('wait', '400')
            browser('click', '[data-add=business]')
            traces = []

            def click(selector):
                count = len(responses)
                browser('click', selector)
                until(lambda: len(responses) > count, timeout=90)
                self.assertIn('Trace: ', responses[-1])
                trace = json.loads((ROOT / responses[-1].split('Trace: ', 1)[1]).read_text(encoding='utf-8'))
                self.assertEqual(trace['workflow'], 'business-center')
                self.assertEqual(trace['status'], 'passed', trace.get('error'))
                traces.append(trace['id'])
                receipt = json.loads((ROOT / trace['output']).read_text(encoding='utf-8'))
                self.assertEqual(receipt['transport'], 'none')
                self.assertFalse(receipt['delivery_verified'])
                browser('wait', f'a[href="/skill-artifacts/{trace["id"]}/trace/"]')
                return receipt

            browser('fill', '[data-biz-run]', source)
            self.assertEqual(browser('get', 'value', '[data-biz-run]'), source)
            intake = click('[data-biz-intake] button')
            lead = intake['record_id']
            replay = click('[data-biz-intake] button')
            self.assertEqual(replay['record_id'], lead)
            self.assertTrue(replay['duplicate_suppressed'])
            browser('select', '[data-biz-lead]', lead)
            tracked = click('[data-biz=track]')
            self.assertTrue(any(row['id'] == lead and row['website_run'] == source and row['status'] == 'In Process'
                                for row in tracked['leads']))
            stamp = (datetime.now(timezone.utc) + timedelta(days=2)).strftime('%Y-%m-%dT12:00:00Z')
            browser('fill', '[data-biz-time]', stamp)
            booking = click('[data-biz-activity] button[value=book]')['record_id']
            follow = click('[data-biz-activity] button[value=follow]')['record_id']
            folder = ROOT / 'var/skill-runs' / traces[-1]
            browser('screenshot', str(folder / 'business-dashboard.png'))
            browser('select', '[data-biz-tenant]', 'beta')
            beta = click('[data-biz-intake] button')
            self.assertEqual(beta['tenant'], 'beta')
            self.assertNotIn(lead, {row['id'] for row in beta['leads']})
            self.assertFalse({booking, follow} & {row['id'] for row in beta['events']})
            alpha_key, beta_key = (_profile(ROOT, tenant)['api_key'] for tenant in ('alpha', 'beta'))
            denials = {}
            for path, key in ((f'Lead/{lead}', beta_key), (f'Meeting/{booking}', beta_key),
                              (f'Task/{follow}', beta_key), (f'Lead/{beta["record_id"]}', alpha_key),
                              ('Role', alpha_key), ('Lead', 'invalid-local-test-key')):
                with self.assertRaises(CRMError) as error:
                    request('GET', path, key)
                self.assertIn(error.exception.status, (401, 403, 404))
                denials[path] = error.exception.status
            self.assertEqual(denials['Lead'], 401)
            compose = ['docker', 'compose', '-p', 'jarvis-espocrm-local', '--env-file',
                       'var/business-crm/compose.env', '-f', 'ops/business-crm/compose.yaml']
            self.assertEqual(subprocess.check_output(
                ['docker', 'port', 'jarvis-espocrm-local-app-1'], text=True, timeout=10).strip(), '')
            self.assertEqual(subprocess.check_output(
                ['docker', 'network', 'inspect', '--format', '{{.Internal}}', 'jarvis-espocrm-local_crm'],
                text=True, timeout=10).strip(), 'true')
            subprocess.run([*compose, 'restart', 'db'], cwd=ROOT, capture_output=True, check=True, timeout=90)
            until(lambda: subprocess.check_output(
                ['docker', 'inspect', '--format', '{{.State.Health.Status}}', 'jarvis-espocrm-local-db-1'],
                text=True, timeout=10).strip() == 'healthy', timeout=60)
            subprocess.run([*compose, 'restart', 'app'], cwd=ROOT, capture_output=True, check=True, timeout=90)
            browser('select', '[data-biz-tenant]', 'alpha')
            restored = click('[data-biz=refresh]')
            self.assertTrue(any(row['id'] == lead and row['website_run'] == source and row['status'] == 'In Process'
                                for row in restored['leads']))
            self.assertTrue({booking, follow} <= {row['id'] for row in restored['events']})
            (folder / 'business-acceptance.json').write_text(json.dumps({
                'website_run': source, 'traces': traces, 'denials': denials, 'persistence_after_restart': True,
                'outbound_messages': False, 'internal_network': True, 'published_ports': [],
                'screenshot': 'business-dashboard.png',
            }, indent=2), encoding='utf-8')
            print(f'Business Center acceptance evidence: {folder}')
            return
        browser('click', '[data-add=skills]')
        cases = [
            ('Research and verify Elias Motors business facts', 'business-research', '.json'),
            ('Build a professional Hebrew mobile business website for Elias Motors', 'website-factory', '.html'),
            ('Audit Elias Motors website for SEO, design and functionality', 'website-audit', '.md'),
            ('Draft a marketing plan for Elias Motors', 'marketing', '.md'),
            ('Review and improve code in core/capabilities/status.py', 'code-review', '.diff'),
            ('Generate an original animated video for Nori and Blink', 'video-factory', '.mp4'),
        ]
        if os.environ.get('JARVIS_TEST_WORKFLOW_REPAIRS') == '1':
            cases = [
                ('Build a premium fictional Italian restaurant website in Netanya in Hebrew and English',
                 'website-factory', '.html'),
                ('Build a business website for Efendi Hotel in Akko using https://efendi-hotel.co.il/?lang=en',
                 'website-factory', '.html'),
                *[(f'Draft a marketing plan for Elias Motors focused on {goal}', 'marketing', '.md')
                  for goal in ('local discovery', 'service education', 'contact usability',
                               'customer feedback', 'repeat visits')],
                ('Generate an original animated video for Nori and Blink', 'video-factory', '.mp4'),
            ]
        if os.environ.get('JARVIS_TEST_IMAGE_FACTORY') == '1':
            cases = [('Build a fictional ceramics studio website called "Clay Current" in Haifa in English with Image Factory images',
                      'website-factory', '.html')]
            if os.environ.get('JARVIS_TEST_IMAGE_COVER') == '1':
                cases.append(('Generate an original animated video for Nori and Blink', 'video-factory', '.mp4'))
        if os.environ.get('JARVIS_TEST_REEL_FACTORY') == '1':
            cases = [(os.environ.get('JARVIS_TEST_REEL_REQUEST',
                                      'Create an illustrated draft reel for beginners about keeping balcony basil alive'),
                      'reel', '.mp4')]
        if os.environ.get('JARVIS_TEST_PRODUCTION_REEL') == '1':
            cases = [('Repurpose reference run 20261128-210316-64f5e573 as a reel with Kokoro', 'reel', '.mp4')]
        if launch_run := os.environ.get('JARVIS_TEST_LAUNCH_PROOF'):
            cases = [(f'Verify launch readiness for website run {launch_run}', 'launch-proof', '.json')]
        if os.environ.get('JARVIS_TEST_LEAD_SIMULATION') == '1':
            cases = [('Run the local WhatsApp lead simulation', 'whatsapp-simulation', '.json')]
        if os.environ.get('JARVIS_TEST_REEL_SERIES') == '1':
            cases = [('Create a reel series about illustrated draft balcony tomato seedlings with Kokoro | illustrated draft mint cuttings in a glass',
                      'reel-series', '.json')]
        if os.environ.get('JARVIS_TEST_ANIME_EDIT') == '1':
            cases = [('Create an original anime edit with a moonlit forest and a cinematic beat',
                      'anime-edit', '.mp4')]
        if os.environ.get('JARVIS_TEST_MUSIC_FACTORY') == '1':
            cases = [(os.environ.get('JARVIS_TEST_MUSIC_REQUEST',
                       'Create original procedural phonk music with 18 seconds at 142 BPM'), 'music', '.wav')]
        if export_request := os.environ.get('JARVIS_TEST_EXPORT_REQUEST'):
            cases = [(export_request, 'social-export', '.json')]
        if request := os.environ.get('JARVIS_TEST_WEBSITE_REQUEST'):
            cases = [(request, 'website-factory', '.html')]
        if style_request := os.environ.get('JARVIS_TEST_STYLE_REQUEST'):
            cases = [(request, family, extension) for request, family, extension in (
                (style_request, 'video-style', '.json'),
                (os.environ.get('JARVIS_TEST_STYLED_EDIT'), 'anime-edit', '.mp4'),
                (os.environ.get('JARVIS_TEST_STYLED_REEL'), 'reel', '.mp4'),
            ) if request and (family != 'video-style' or request != 'reuse')]
        if os.environ.get('JARVIS_TEST_TREND_VIDEO') == '1':
            cases = [('Generate an original animated video for Nori and Blink, trend-driven, trend profile music',
                      'video-factory', '.mp4')]
        if os.environ.get('JARVIS_TEST_VIRAL_RADAR') == '1':
            cases = [('Refresh Viral Radar for trend profile music', 'viral-radar', '.json')]
        radar_references = os.environ.get('JARVIS_TEST_RADAR_REFERENCES') == '1'
        if radar_references:
            cases = [('Refresh Viral Radar for trend profile anime '
                      'https://www.youtube.com/shorts/cMkp5zwcrZA '
                      'https://www.tiktok.com/@scout2015/video/6718335390845095173 '
                      'https://www.instagram.com/reel/Dd1gQBsCWE8/', 'viral-radar', '.json')]
        retry_id = os.environ.get('JARVIS_TEST_RETRY_MARKETING')
        if retry_id:
            cases = [(f'Retry workflow {retry_id}', 'marketing', '.md')]
        selected = os.environ.get('JARVIS_TEST_SKILL_WORKSTATION_CASE')
        if selected:
            cases = [case for case in cases if case[1] == selected]
            self.assertTrue(cases, f'Unknown live test case: {selected}')
        marketing_outputs = set()
        for request, workflow, extension in cases:
            count = len(responses)
            if retry_id:
                self.assertRegex(retry_id, r'^\d{8}-\d{6}-[a-f0-9]{8}$')
                browser('wait', '--text', '157 harvested instructions')
                browser('eval', f"document.querySelector('[data-run=\"{retry_id}\"]').open = true")
                browser('click', f'[data-skill-retry="{retry_id}"]')
            elif workflow == 'viral-radar' and not radar_references:
                browser('wait', '--text', 'Viral Radar')
                browser('click', '[data-trend-refresh=music]')
            else:
                browser('fill', '.composer input', request)
                browser('press', 'Enter')
            until(lambda: len(responses) > count,
                  timeout=720 if 'style profile' in request else
                  {'reel': 540, 'website-factory': 540, 'reel-series': 780, 'music': 590}.get(workflow, 320))
            relative = responses[-1].split('Trace: ', 1)[1]
            trace = json.loads((ROOT / relative).read_text(encoding='utf-8'))
            self.assertEqual(trace['workflow'], workflow)
            self.assertEqual(trace['status'], 'passed', trace.get('error'))
            if retry_id:
                self.assertEqual(trace['retry_of'], retry_id)
                self.assertEqual(trace['steps'][0]['status'], 'reused')
            deliverable = ROOT / trace['output']
            self.assertEqual(deliverable.suffix, extension)
            if workflow == 'whatsapp-simulation':
                receipt = json.loads(deliverable.read_text(encoding='utf-8'))
                self.assertTrue(receipt['synthetic'])
                self.assertFalse(receipt['external_transport'])
                self.assertFalse(receipt['delivery_verified'])
                self.assertEqual(len(receipt['checks']), 7)
                self.assertTrue(all(row['status'] == 'pass' for row in receipt['checks']))
                browser('wait', '--text', '115 source records')
                browser('fill', '[data-source-filter]', 'blocked')
                browser('wait', '--text', 'Private link withheld · blocked')
            if workflow == 'launch-proof':
                proof = json.loads(deliverable.read_text(encoding='utf-8'))
                self.assertEqual(proof['source_run'], launch_run)
                self.assertEqual(proof['status'], 'pass')
                self.assertFalse(proof['production_authorized'])
                self.assertEqual(len(proof['security_checks']), 20)
                self.assertGreaterEqual(len(proof['browser_checks']), 3)
                self.assertTrue(all(row['screenshot'] for row in proof['browser_checks']))
            if workflow == 'viral-radar':
                evidence = json.loads(deliverable.read_text(encoding='utf-8'))
                self.assertEqual({item['id'] for item in evidence['method_references']}, {'viral-scout', 'last30days'})
                if radar_references:
                    self.assertEqual({row['platform'] for row in evidence['public_references']}, {'youtube', 'tiktok', 'instagram'})
                    youtube = next(row for row in evidence['public_references'] if row['platform'] == 'youtube')
                    self.assertEqual(youtube['verification'], 'public embed metadata')
                    self.assertIn('Pokémon', {hit['topic'] for hit in youtube['title_matches']})
                    self.assertNotIn('views', youtube)
                    browser('wait', '--text', '3 public references checked')
                elif evidence['selected_opportunity']:
                    browser('wait', '--text', evidence['selected_opportunity']['topic'])
            if workflow == 'reel':
                steps = {step['name']: step for step in trace['steps']}
                self.assertTrue(any(s['id'] == 'remotion/remotion-render' for s in steps['render']['skills']))
                receipt = json.loads((ROOT / steps['verify']['output']).read_text(encoding='utf-8'))
                expected = (1080, 1920, 'aac') if receipt.get('production') else (720, 1280, 'aac')
                self.assertEqual((receipt['width'], receipt['height'], receipt['audio']), expected)
                if os.environ.get('JARVIS_TEST_PRODUCTION_REEL') == '1':
                    self.assertTrue(receipt['production'])
                    self.assertGreaterEqual(receipt['validated_scene_count'], 5)
                    self.assertGreaterEqual(receipt['visible_cut_count'], 4)
                    self.assertGreater(receipt['word_count'], 20)
                    self.assertTrue({'footage', 'trend-evidence', 'style'}.issubset(steps))
                if 'style profile' in request:
                    self.assertTrue(json.loads((deliverable.parent / 'reel-props.json').read_text(encoding='utf-8'))['style']['profile'])
            if workflow == 'anime-edit':
                receipt = json.loads((deliverable.parent / 'anime-edit-qa.json').read_text(encoding='utf-8'))
                self.assertGreaterEqual(receipt['beat_cut_count'], 2)
                if 'style profile' in request:
                    self.assertTrue(json.loads((deliverable.parent / 'edit-timeline.json').read_text(encoding='utf-8'))['style_profile'])
            if workflow == 'video-style':
                profile = json.loads(deliverable.read_text(encoding='utf-8'))
                self.assertEqual(profile['id'], trace['id'])
                self.assertEqual(len(profile['source']['sha256']), 64)
                self.assertGreater(len(profile['cuts_seconds']), 1)
                self.assertGreater(len(profile['audio']['beats_seconds']), 3)
            if workflow == 'reel-series':
                episodes = json.loads(deliverable.read_text(encoding='utf-8'))['episodes']
                self.assertEqual(len({episode['id'] for episode in episodes}), 2)
                self.assertTrue(all((ROOT / episode['output']).is_file() for episode in episodes))
            if workflow == 'music':
                receipt = json.loads((deliverable.parent / 'master-qa.json').read_text(encoding='utf-8'))
                self.assertGreater(receipt['duration_seconds'], 9)
                self.assertTrue((deliverable.parent / 'images/image-960.webp').is_file())
            if workflow == 'social-export':
                with ZipFile(deliverable.parent / 'export.zip') as package:
                    metadata = json.loads(package.read('metadata.json'))
                    self.assertEqual(metadata['publish_status'], 'local_only')
                    self.assertIn('master.wav' if not metadata['platforms'] else 'video.mp4', package.namelist())
                    evidence_path = ROOT / 'var/skill-runs' / metadata['source_run'] / 'trend-evidence.json'
                    if evidence_path.is_file() and not json.loads(evidence_path.read_text(encoding='utf-8')).get('social_posts'):
                        self.assertEqual(package.read('trend-evidence.json'), evidence_path.read_bytes())
                browser('wait', '--text', 'Prepared exports')
                link = f'.skill-export-queue [data-skill-artifact="{trace["id"]}"]'
                browser('wait', link)
                self.assertIn(f'/skill-artifacts/{trace["id"]}/zip/', browser('get', 'attr', link, 'href'))
            self.assertGreater(deliverable.stat().st_size, 0)
            if workflow == 'marketing':
                marketing_outputs.add(deliverable.read_text(encoding='utf-8'))
            if workflow == 'website-factory' and 'fictional' in request:
                if 'Image Factory' in request:
                    from hashlib import sha256
                    receipt = ROOT / 'var/skill-runs' / trace['id'] / 'images/provenance.json'
                    origin = json.loads(receipt.read_text(encoding='utf-8'))
                    self.assertEqual(origin['mode'], 'illustration')
                    with ZipFile(receipt.parent.parent / 'website.zip') as bundle:
                        self.assertNotIn('assets/workshop-960.webp', bundle.namelist())
                        self.assertEqual(sha256(bundle.read('assets/image-960.webp')).hexdigest(),
                                         origin['derivatives'][1]['sha256'])
                    browser('open', f'{server.origin}/skill-artifacts/{trace["id"]}/site/index.html')
                    self.assertTrue(json.loads(browser('eval', "document.querySelector('.study img').naturalWidth > 0")))
                    browser('open', server.origin + '/?mode=command')
                    browser('wait', '.composer input')
                    print(f'{workflow}: {trace["output"]} | {relative}', flush=True)
                    continue
                self.assertIn('dir="rtl"', deliverable.read_text(encoding='utf-8'))
                self.assertIn('dir="ltr"', (deliverable.parent / 'alternate/index.html').read_text(encoding='utf-8'))
                browser('open', f'{server.origin}/skill-artifacts/{trace["id"]}/site/index.html')
                browser('click', '.language-link')
                self.assertEqual(json.loads(browser('eval', 'document.documentElement.lang')), 'en')
                browser('open', server.origin + '/?mode=command')
                browser('wait', '.composer input')
            if workflow == 'code-review':
                subprocess.run(['git', 'apply', '--check', '--', str(deliverable)], cwd=ROOT, check=True)
            if workflow == 'video-factory':
                steps = {step['name']: step for step in trace['steps']}
                self.assertEqual(steps['story']['writer'], 'lmstudio_qwen')
                if 'trend-evidence' in steps:
                    evidence = json.loads((ROOT / steps['trend-evidence']['output']).read_text(encoding='utf-8'))
                    self.assertEqual(evidence['profile'], 'music')
                    self.assertIsNotNone(evidence['ranked'][0]['days_7'])
                    self.assertFalse(evidence['publication_approved'])
                    self.assertIn('trend', orchestration.activity_snapshot(ROOT)['runs'][0]['links'])
                if os.environ.get('JARVIS_TEST_IMAGE_COVER') == '1':
                    cover = ROOT / 'var/skill-runs' / trace['id'] / 'images/provenance.json'
                    self.assertEqual(json.loads(cover.read_text(encoding='utf-8'))['consumer'], 'video')
            print(f'{workflow}: {trace["output"]} | {relative}', flush=True)
        browser('wait', '--text', '157 harvested instructions')
        visible = browser('eval', "document.querySelector('[data-id=skills]')?.innerText || ''")
        self.assertEqual(len(marketing_outputs), sum(workflow == 'marketing' for _, workflow, _ in cases))
        self.assertIn(cases[-1][1], visible)
        self.assertIn('157 harvested instructions', visible)
        browser('eval', "document.querySelector('[data-id=skills]').scrollIntoView()")
        browser('screenshot', str(ROOT / 'var' / 'skill-runs' / 'dashboard-skills.png'))

    def verify_unified_workspace(self, browser, until, responses, origin):
        from datetime import datetime, timedelta, timezone
        from urllib.request import urlopen

        evidence = ROOT / 'var' / 'ui-redesign' / ('acceptance-' + uuid.uuid4().hex[:8])
        evidence.mkdir(parents=True)

        def capture(name):
            browser('screenshot', str(evidence / (name + '.png')))

        def run(click):
            previous = len(responses)
            click()
            until(lambda: len(responses) > previous, timeout=60)
            self.assertIn('Trace: ', responses[-1])
            relative = responses[-1].split('Trace: ', 1)[1]
            trace = json.loads((ROOT / relative).read_text(encoding='utf-8'))
            self.assertEqual((trace['workflow'], trace['status']), ('business-center', 'passed'), trace.get('error'))
            return trace, json.loads((ROOT / trace['output']).read_text(encoding='utf-8'))

        def no_overflow():
            self.assertEqual(browser('eval', 'document.documentElement.scrollWidth <= innerWidth'), 'true')
            self.assertEqual(browser('eval', 'document.body.scrollWidth <= innerWidth'), 'true')

        browser('open', origin)
        browser('set', 'viewport', '1440', '960')
        browser('wait', '[data-connection][data-online=true]')
        browser('wait', '#page-title')
        self.assertEqual(browser('get', 'text', '#page-title'), 'JARVIS')
        browser('wait', '.u-run-list li')
        self.assertEqual(browser('get', 'attr', 'html', 'data-appearance'), 'light')
        no_overflow()
        capture('desktop-overview')

        browser('click', '.u-sidebar [data-route=conversation]')
        fixture = '20261128-102240-351caa54'
        browser('fill', '.composer input', f'Create synthetic business lead for website run {fixture} in alpha')
        browser('click', '.u-sidebar [data-route=calendar]')
        browser('wait', '[data-workspace-panel=calendar]')
        browser('back')
        browser('wait', '.composer input')
        self.assertIn(fixture, browser('get', 'value', '.composer input'))
        browser('press', 'Control+k')
        browser('wait', '.palette')
        browser('press', 'Escape')
        start, initial = run(lambda: browser('click', '.composer .primary'))
        lead = initial['record_id']
        browser('click', '.u-sidebar [data-route=business]')
        browser('wait', '.crm-table')
        capture('desktop-crm-table')
        browser('click', '[data-biz-display=kanban]')
        selector = f'[data-move-lead="{lead}"]'
        stage = browser('get', 'attr', selector, 'data-stage')
        moved, updated = run(lambda: browser('click', selector))
        self.assertEqual(next(item['status'] for item in updated['leads'] if item['id'] == lead),
                         'In Process' if stage == 'contacted' else 'New')
        browser('wait', f'[data-move-lead="{lead}"][data-stage={"new" if stage == "contacted" else "contacted"}]')
        restored, _ = run(lambda: browser('click', selector))
        browser('wait', f'[data-move-lead="{lead}"][data-stage={stage}]')
        browser('click', f'[data-select-lead="{lead}"]')
        self.assertEqual(browser('get', 'value', '[data-biz-lead]'), lead)
        self.assertEqual(browser('get', 'attr', '[data-biz-time]', 'type'), 'datetime-local')
        stamp = (datetime.now(timezone.utc) + timedelta(days=7)).strftime('%Y-%m-%dT12:30')
        browser('fill', '[data-biz-time]', stamp)
        native_fill = browser('get', 'value', '[data-biz-time]') == stamp
        if not native_fill:
            browser('eval', "(() => {const input=document.querySelector('[data-biz-time]');"
                    f"input.value={json.dumps(stamp)};input.dispatchEvent(new Event('input',{{bubbles:true}}));}})()")
        self.assertEqual(browser('get', 'value', '[data-biz-time]'), stamp)
        self.assertEqual(browser('eval', "document.querySelector('[data-biz-activity]').checkValidity()"), 'true')
        scheduled, board = run(lambda: browser('click', '[data-biz-activity] button[value=follow]'))
        self.assertIn(scheduled['id'], browser('get', 'attr', '.crm-pipeline a', 'href'))
        self.assertTrue(any(item['lead'] == lead and item['kind'] == 'follow-up' and
                            item['utc'] == stamp.replace('T', ' ') + ':00' for item in board['events']))
        browser('click', '[data-theme-switch]')
        self.assertEqual(browser('get', 'attr', 'html', 'data-appearance'), 'dark')
        capture('desktop-crm-kanban-dark')

        browser('click', '.u-sidebar [data-route=factories]')
        browser('wait', f'[data-run="{scheduled["id"]}"]')
        browser('click', '[data-factory-tab=catalog]')
        browser('wait', '[data-integration-filter]')
        browser('fill', '[data-integration-filter]', 'EspoCRM')
        browser('wait', '[data-integration=business-center]')
        browser('click', '[data-factory-tab=radar]')
        browser('wait', '[data-trend-refresh=music]')
        browser('click', '[data-factory-tab=exports]')
        browser('wait', '[data-factory-view=exports]')
        browser('click', '[data-factory-tab=runs]')
        browser('click', f'[data-run="{scheduled["id"]}"] summary')
        trace_link = browser('get', 'attr', f'[data-run="{scheduled["id"]}"] [data-kind=trace]', 'href')
        with urlopen(origin + trace_link, timeout=10) as response:
            self.assertEqual(json.load(response)['id'], scheduled['id'])
        browser('click', '.u-sidebar [data-route=system]')
        browser('wait', '[data-workspace-panel=services]')
        browser('click', '.u-tabs [data-tab=system]')
        browser('wait', '[data-workspace-panel=system]')
        browser('click', '.u-sidebar [data-route=settings]')
        browser('wait', '[data-workspace-panel=settings] select')
        for width in ('980', '730', '390'):
            browser('set', 'viewport', width, '844')
            no_overflow()
        browser('click', '[data-language]')
        self.assertEqual(browser('get', 'attr', 'html', 'dir'), 'rtl')
        self.assertEqual(browser('get', 'attr', 'html', 'lang'), 'he')
        browser('click', '.u-menu')
        browser('click', '.u-sidebar [data-route=business]')
        browser('wait', '--text', 'מרכז עסקי')
        no_overflow()
        capture('mobile-crm-rtl')
        browser('click', '.u-menu')
        browser('click', '.u-sidebar [data-route=overview]')
        no_overflow()
        capture('mobile-overview-rtl')
        browser('reload')
        browser('wait', '[data-connection][data-online=true]')
        self.assertEqual(browser('get', 'attr', 'html', 'dir'), 'rtl')
        self.assertEqual(browser('get', 'attr', 'html', 'data-appearance'), 'dark')
        browser('click', '.u-menu')
        browser('click', '.u-sidebar [data-route=command-center]')
        browser('wait', '#workspace')
        self.assertEqual(browser('get', 'attr', 'html', 'dir'), 'ltr')
        browser('click', '[data-home-legacy]')
        browser('wait', '#workspace-main')
        self.assertIn(browser('errors'), ('', 'No page errors', 'No errors'))
        (evidence / 'acceptance.json').write_text(json.dumps({
            'traces': [row['id'] for row in (start, moved, restored, scheduled)],
            'date_entered_by_browser_fill': native_fill,
            'checks': ['live conversation', 'back navigation with preserved draft', 'keyboard command palette',
                       'CRM table and Kanban', 'persisted stage changes', 'UTC follow-up date picker',
                       'artifact link', 'navigation', 'Hebrew RTL', 'theme persistence', 'mobile menu',
                       'legacy widget mode', 'no horizontal overflow at 390, 730, 980 and 1440'],
            'screenshots': sorted(path.name for path in evidence.glob('*.png'))
        }, indent=2), encoding='utf-8')
        print(f'Unified UI acceptance: {evidence}')
