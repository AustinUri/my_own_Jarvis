import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import numpy as np

from agent.policy import RequestPolicy
from agent.provider import ProviderError
from core.config import AppConfig
from core.events import AssistantState
from core.orchestrator import Orchestrator
from stt.whisper_engine import WhisperEngine
from wakeword.listener import WakeWordEvent


class VoiceIntegrityTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch('core.orchestrator.ToolRegistry'))
        self.runtime = Orchestrator(Path(directory), AppConfig(wake_word_enabled=False, voice_enabled=False))
        self.addCleanup(self.runtime.agent.memory._db.close)

    def test_no_speech_never_runs_decoder(self):
        engine = WhisperEngine()
        engine.transcribe = Mock(side_effect=AssertionError('Whisper must not receive non-speech audio'))
        noise = np.random.default_rng(2).integers(-1800, 1800, (1600, 1), dtype=np.int16)
        for audio in (np.zeros((1600, 1), dtype=np.int16), noise):
            with self.subTest(rms=float(np.std(audio))), patch('sounddevice.InputStream') as stream:
                stream.return_value.__enter__.return_value.read.return_value = (audio, False)
                self.assertEqual(engine.transcribe_microphone_command(max_seconds=2), '')
        self.assertNotIn('initial_prompt', engine._build_transcribe_kwargs(command_mode=True))

    def test_manual_capture_waits_through_pauses_and_requires_release(self):
        engine = WhisperEngine()
        engine.has_speech = Mock(return_value=True)
        engine.transcribe = Mock(return_value='finished')
        frame = np.zeros((1600, 1), dtype=np.int16)
        with patch('sounddevice.InputStream') as stream:
            read = stream.return_value.__enter__.return_value.read
            read.return_value = frame, False
            self.assertEqual(engine.transcribe_microphone_command(
                released=lambda: read.call_count >= 28, max_seconds=4), 'finished')
            self.assertEqual(read.call_count, 28)
            engine.transcribe.reset_mock()
            self.assertEqual(engine.transcribe_microphone_command(
                released=lambda: False, max_seconds=2), '')
            engine.transcribe.assert_not_called()

    def test_manual_release_and_cancel_belong_to_capture_source(self):
        runtime = self.runtime
        runtime._submit_request = Mock()
        runtime.interrupt_current_reply = Mock()
        runtime.handle_talk('keyboard', 'press')
        runtime.handle_talk('dashboard', 'release')
        runtime.handle_talk('dashboard', 'cancel')
        self.assertFalse(runtime._talk_release.is_set())
        self.assertFalse(runtime._talk_cancel.is_set())
        runtime.handle_talk('keyboard', 'release')
        self.assertTrue(runtime._talk_release.is_set())
        runtime.handle_talk('keyboard', 'cancel')
        self.assertFalse(runtime._talk_cancel.is_set())
        runtime._submit_request.assert_called_once()
        runtime.interrupt_current_reply.assert_called_once()

    def test_echo_and_invalid_events_cannot_enter_history(self):
        runtime = self.runtime
        runtime._recent_spoken = 'The requested report is ready for you.'
        runtime._speaker_ready_at = time.monotonic()
        runtime.whisper.transcribe_microphone_command = Mock(return_value='requested report is ready')
        runtime._capture_then_process_voice(False, runtime._voice_generation, time.monotonic())
        self.assertEqual(runtime.agent.memory.history(), [])
        self.assertEqual(runtime._state, AssistantState.IDLE)
        runtime.whisper.transcribe_microphone_command.reset_mock()
        runtime._capture_then_process_voice(False, runtime._voice_generation, time.monotonic() - 11)
        runtime._capture_then_process_voice(False, runtime._voice_generation - 1, time.monotonic())
        runtime.whisper.transcribe_microphone_command.assert_not_called()

    def test_next_press_can_interrupt_the_previous_voice_reply(self):
        runtime = self.runtime
        runtime._talk_source = 'keyboard'
        runtime._capture_voice_text = Mock(return_value='read the report')
        runtime._submit_request = Mock()
        runtime.speaker.stop = Mock(return_value='Speech interrupted.')

        def reply(*_, **__):
            runtime._set_state(AssistantState.SPEAKING)
            runtime.handle_talk('keyboard', 'press')

        runtime._run_pipeline = reply
        runtime._capture_then_process_voice(False, runtime._voice_generation, time.monotonic(), True)
        runtime.speaker.stop.assert_called_once_with(force=True)
        self.assertEqual(runtime._talk_source, 'keyboard')

    def test_wake_followup_terminates_and_stale_wake_is_ignored(self):
        runtime = self.runtime
        runtime._play_wake_beep = Mock()
        runtime._run_pipeline = Mock()
        runtime.whisper.transcribe_microphone_command = Mock(side_effect=['hello', "that's all.", 'unexpected'])
        runtime._capture_then_process_voice(True, runtime._voice_generation, time.monotonic())
        runtime._run_pipeline.assert_called_once_with('hello', voice=True)
        self.assertEqual(runtime.whisper.transcribe_microphone_command.call_count, 2)
        self.assertFalse(runtime._conversation_active)
        self.assertEqual(runtime._state, AssistantState.IDLE)
        self.assertEqual([row['role'] for row in runtime.agent.memory.history()], ['user', 'assistant'])
        runtime.config.wake_word_enabled = True
        runtime._submit_request = Mock()
        runtime._on_wake_word_detected(WakeWordEvent(detected_at=time.monotonic() - 4), runtime._wake_generation)
        runtime._on_wake_word_detected(WakeWordEvent(), runtime._wake_generation - 1)
        runtime._submit_request.assert_not_called()
        self.assertFalse(runtime._is_stop_listening_phrase('Please explain how to cancel my subscription'))

    def test_late_decoder_result_cannot_enter_history(self):
        runtime = self.runtime
        clock = Mock(return_value=100.0)

        def slow_decode(**kwargs):
            kwargs['on_decode']()
            clock.return_value = 131.0
            return 'A delayed but plausible transcript.'

        runtime.whisper.transcribe_microphone_command = slow_decode
        with patch('core.orchestrator.time.monotonic', clock):
            runtime._capture_then_process_voice(False, runtime._voice_generation, 100.0)
        self.assertEqual(runtime.agent.memory.history(), [])

    def test_voice_tools_require_typed_input_for_sensitive_actions(self):
        voice = RequestPolicy.from_text('Call a contact or lock Windows', voice=True)
        for tool in ('phone_call_contact', 'lock_computer', 'calendar_create_event', 'coding_commit'):
            self.assertFalse(voice.authorize(tool)[0])
        self.assertTrue(voice.authorize('tell_time')[0])
        self.assertTrue(RequestPolicy.from_text('lock Windows').authorize('lock_computer')[0])
        runtime = self.runtime
        runtime.agent._run_agent_loop = Mock(side_effect=ProviderError('synthetic'))
        answer = runtime.agent.process('lock computer', voice=True)
        self.assertEqual(answer.intent, 'voice-confirmation')
        runtime.tools.run.assert_not_called()
