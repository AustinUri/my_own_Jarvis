import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent.chatgpt_plan import _stream_answer
from core.capabilities.orchestration import run
from core.capabilities.workflow_inputs import marketing_plan


class RepairTests(unittest.TestCase):
    def test_marketing_rejects_spend_and_retries_using_model_json(self):
        bad = {'objective': 'Use paid ads now', 'audience': 'Local customers',
               'experiments': [{'channel': 'website', 'action': 'Run a page test', 'metric': 'Count visits'},
                               {'channel': 'referrals', 'action': 'Ask for referrals', 'metric': 'Count referrals'}]}
        good = {**bad, 'objective': 'Make services clear to customers'}
        raw = [{'content': json.dumps(value), 'usage': {'input_tokens': 8}} for value in (bad, good)]
        with (
            tempfile.TemporaryDirectory() as folder,
            patch('services.local_ai_runtime.loaded_models', return_value=['qwen/qwen3.5-9b']),
            patch('agent.provider.OpenAICompatibleProvider.chat_without_reasoning', side_effect=raw) as ask,
        ):
            receipt = {}
            result = marketing_plan('Draft a plan', {}, '', receipt, Path(folder))
            self.assertIn(good['objective'], result.read_text(encoding='utf-8'))
            self.assertEqual(len(receipt['model_outputs']), 2)
            self.assertIn('Previous answer rejected', ask.call_args[0][0])

    def test_retry_reuses_facts_and_preserves_failed_trace(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            request = 'Draft a marketing plan for a new bakery'
            with patch('core.capabilities.workflow_inputs.marketing_plan', side_effect=ValueError('Bad output')):
                failed = run(root, 'marketing', request)
            self.assertEqual(failed['status'], 'failed')
            def recovered(request, facts, notes, receipt, job):
                result = job / 'marketing.md'
                result.write_text('Validated plan', encoding='utf-8')
                return result
            # This isolates the retry controller from the local model and skill cache.
            with (
                patch('core.capabilities.orchestration.instruction_context', return_value=([], '')),
                patch('core.capabilities.workflow_inputs.marketing_plan', side_effect=recovered),
            ):
                resumed = run(root, 'workflow-retry', '', resume=failed['id'])
            self.assertEqual(resumed['retry_of'], failed['id'])
            self.assertEqual([step['status'] for step in resumed['steps']], ['reused', 'passed'])
            self.assertEqual(json.loads((root / failed['trace_path']).read_text())['status'], 'failed')

    def test_chatgpt_completed_stream_without_deltas_has_final_text(self):
        event = {'type': 'response.completed', 'response': {'output': [
            {'type': 'message', 'content': [{'type': 'output_text', 'text': 'החיבור תקין'}]}]}}
        data = io.BytesIO(b'data: ' + json.dumps(event).encode() + b'\n\n')
        self.assertEqual(_stream_answer(data), 'החיבור תקין')
