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
        self.assertFalse(runtime_plan(workstation_workflow('Create a Reel Factory draft'), ''))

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
        browser('open', server.origin)
        browser('wait', '.composer input')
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
            else:
                browser('fill', '.composer input', request)
                browser('press', 'Enter')
            until(lambda: len(responses) > count, timeout=320)
            relative = responses[-1].split('Trace: ', 1)[1]
            trace = json.loads((ROOT / relative).read_text(encoding='utf-8'))
            self.assertEqual(trace['workflow'], workflow)
            self.assertEqual(trace['status'], 'passed', trace.get('error'))
            if retry_id:
                self.assertEqual(trace['retry_of'], retry_id)
                self.assertEqual(trace['steps'][0]['status'], 'reused')
            deliverable = ROOT / trace['output']
            self.assertEqual(deliverable.suffix, extension)
            self.assertGreater(deliverable.stat().st_size, 0)
            if workflow == 'marketing':
                marketing_outputs.add(deliverable.read_text(encoding='utf-8'))
            if workflow == 'website-factory' and 'fictional' in request:
                if 'Image Factory' in request:
                    from hashlib import sha256
                    from zipfile import ZipFile
                    receipt = ROOT / 'var/skill-runs' / trace['id'] / 'images/provenance.json'
                    origin = json.loads(receipt.read_text(encoding='utf-8'))
                    self.assertEqual(origin['mode'], 'illustration')
                    with ZipFile(receipt.parent.parent / 'website.zip') as bundle:
                        self.assertNotIn('assets/workshop-960.webp', bundle.namelist())
                        self.assertEqual(sha256(bundle.read('assets/image-960.webp')).hexdigest(),
                                         origin['derivatives'][1]['sha256'])
                    browser('open', f'{server.origin}/skill-artifacts/{trace["id"]}/site/index.html')
                    self.assertTrue(json.loads(browser('eval', "document.querySelector('.study img').naturalWidth > 0")))
                    browser('open', server.origin)
                    browser('wait', '.composer input')
                    print(f'{workflow}: {trace["output"]} | {relative}', flush=True)
                    continue
                self.assertIn('dir="rtl"', deliverable.read_text(encoding='utf-8'))
                self.assertIn('dir="ltr"', (deliverable.parent / 'alternate/index.html').read_text(encoding='utf-8'))
                browser('open', f'{server.origin}/skill-artifacts/{trace["id"]}/site/index.html')
                browser('click', '.language-link')
                self.assertEqual(json.loads(browser('eval', 'document.documentElement.lang')), 'en')
                browser('open', server.origin)
                browser('wait', '.composer input')
            if workflow == 'code-review':
                subprocess.run(['git', 'apply', '--check', '--', str(deliverable)], cwd=ROOT, check=True)
            if workflow == 'video-factory':
                self.assertEqual(trace['steps'][0]['writer'], 'lmstudio_qwen')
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
