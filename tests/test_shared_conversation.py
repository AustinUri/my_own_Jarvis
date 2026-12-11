import json
import time
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from agent.conversation import ConversationMemory
from agent.jarvis_agent import JarvisAgent
from agent.provider import ProviderError, _stream_message
from core.config import AppConfig
from core.events import AssistantReply
from core.orchestrator import Orchestrator


class SharedConversationTests(unittest.TestCase):
    def test_repeated_turns_pending_turn_and_context_survive_restart(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'conversation.sqlite3'
            memory = ConversationMemory(2, path)
            for _ in range(2):
                memory.finish(memory.start('same question'), 'same answer')
            pending = memory.start('interrupted')
            restored = ConversationMemory(2, path)
            self.assertEqual([m['content'] for m in restored.history()],
                             ['same question', 'same answer'] * 2 + ['interrupted'])
            self.assertEqual(len(restored.snapshot()), 4)
            restored.finish(pending, 'recovered')
            restored.finish(pending, 'duplicate')
            self.assertEqual(restored.history()[-1]['content'], 'recovered')
            restored.clear()
            self.assertEqual(memory.history(), [])
            memory._db.close()
            restored._db.close()

    def test_typed_followups_during_interrupted_voice_keep_context_and_order(self):
        with TemporaryDirectory() as folder, patch('core.orchestrator.ToolRegistry'):
            runtime = Orchestrator(Path(folder), AppConfig(wake_word_enabled=False))
            runtime._capture_voice_text = Mock(return_value='check the blue lantern')
            prior_context = []

            def reply(text, **_):
                prior_context.append([row['content'] for row in runtime.agent.memory.snapshot()])
                return AssistantReply(user_language='en', intent='chat', gui_text=f'Answer: {text}',
                                      spoken_text=text, raw_user_text=text)

            def speak(text):
                self.assertEqual(runtime.agent.memory.history()[-1]['content'], f'Answer: {text}')
                if text == 'check the blue lantern':
                    runtime.process_user_text('repeat')
                    runtime.process_user_text('repeat')
                    self.assertTrue(runtime.interrupt_current_reply())
                    return 'Speech interrupted.'
                return 'Spoken with synthetic speaker.'

            runtime.agent._process = reply
            runtime.speaker = Mock(speak=Mock(side_effect=speak), stop=Mock(return_value='Speech interrupted.'))
            self.addCleanup(runtime.agent.memory._db.close)
            runtime._busy = True
            runtime._run_requests(runtime._capture_then_process_voice,
                                  (False, runtime._voice_generation, time.monotonic()))
            self.assertEqual([m['content'] for m in runtime.agent.memory.history() if m['role'] == 'user'],
                             ['check the blue lantern', 'repeat', 'repeat'])
            self.assertEqual(prior_context[1], ['check the blue lantern', 'Answer: check the blue lantern'])
            self.assertEqual(len(prior_context[2]), 4)
            self.assertFalse(runtime._busy)

    def test_sse_reassembles_tools_and_previews_only_gui_text(self):
        previews = []
        raw = '{"intent":"chat","gui_text":"שלום\\nhello","spoken_text":"English"}'
        chunks = [dict(reasoning_content='private reasoning'), dict(content=raw[:39]), dict(content=raw[39:])]

        def stream(deltas, finish='stop'):
            return [b'data: ' + json.dumps({'choices': [{'delta': delta}]}).encode() for delta in deltas] + [
                b'data: ' + json.dumps({'choices': [{'delta': {}, 'finish_reason': finish}]}).encode(),
                b'data: [DONE]',
            ]

        with patch('agent.provider.time.monotonic', side_effect=[10, 11]):
            result = _stream_message(stream(chunks), lambda text: previews.append(JarvisAgent._preview_gui_text(text)))
        self.assertEqual(result['content'], raw)
        self.assertTrue(previews[0])
        self.assertEqual(previews[-1], 'שלום\nhello')
        fragments = [
            dict(tool_calls=[dict(index=0, id='lookup1', function=dict(name='lookup', arguments='{"x":'))]),
            dict(tool_calls=[dict(index=0, function=dict(arguments='1}'))]),
        ]
        callback = Mock()
        tool = _stream_message(stream(fragments, 'tool_calls'), callback)['tool_calls'][0]
        self.assertEqual(tool['function']['arguments'], '{"x":1}')
        callback.assert_not_called()
        with self.assertRaises(ProviderError):
            _stream_message(stream(chunks)[:-2], Mock())
