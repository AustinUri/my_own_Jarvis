from __future__ import annotations

import json
import re
import threading
import time
from collections import deque
from difflib import SequenceMatcher
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from core.config import AppConfig
from core.events import AssistantReply, AssistantState
from core.resource_governor import ResourceGovernor
from agent.jarvis_agent import JarvisAgent
from stt.whisper_engine import WhisperEngine
from tools.registry import ToolRegistry
from tts.speaker import Speaker
from wakeword.listener import WakeWordEvent, WakeWordListener

WAKEWORD_PREFIX_RE = re.compile(
    r"^\s*(?:hey\s+jarvis|jarvis|wake\s+up\s+jarvis|היי\s+ג[׳']?רוויס|ג[׳']?רוויס)(?!\w)\s*[,，:;\-]?\s*",
    re.IGNORECASE,
)
STOP_LISTENING_RE = re.compile(
    r"\b(?:stop listening|goodbye|go to sleep|that's all|that is all|cancel|thanks goodbye)\b|(?:תפסיק להקשיב|להפסיק להקשיב|להתראות|לך לישון|זה הכל|תודה ביי)",
    re.IGNORECASE,
)


class Orchestrator(QObject):
    VOICE_DECODE_MAX_AGE = 30.0
    state_changed = Signal(str)
    transcript_ready = Signal(str, str)
    response_ready = Signal(str, str)
    spoken_text_ready = Signal(str)
    log_ready = Signal(str)
    error_raised = Signal(str)
    skill_activity_ready = Signal(dict)
    conversation_changed = Signal()
    conversation_preview = Signal(int, str)

    def __init__(self, base_dir: Path, config: AppConfig, *, conversation_path: Path | None = None):
        super().__init__()
        self.base_dir = base_dir
        self.config = config
        self.tools = ToolRegistry(base_dir, config)
        self.agent = JarvisAgent(config, self.tools, log=self.log_ready.emit, conversation_path=conversation_path)
        self.agent.skill_activity = self.skill_activity_ready.emit
        self.resource_governor = ResourceGovernor(config)
        self.speaker = Speaker(config)
        self.aliases_path = base_dir / 'memory' / 'custom_aliases.json'
        self._ensure_custom_aliases_file()
        self.whisper = WhisperEngine(
            model_name=config.stt_model_name,
            silence_threshold=config.silence_threshold,
            mic_name=config.mic_name,
            language_mode=config.language_mode,
            accent_assist_enabled=config.accent_assist_enabled,
            aliases_path=self.aliases_path,
            backend=config.stt_backend,
            whisper_cpp_path=config.whisper_cpp_path,
            base_dir=base_dir,
        )
        self.wake_listener = WakeWordListener(
            threshold=config.wake_word_threshold,
            mic_name=config.mic_name,
            vad_threshold=config.wake_vad_threshold,
        )
        self.whisper.command_min_seconds = config.command_min_seconds
        self.whisper.command_preroll_seconds = config.command_preroll_seconds
        self._busy = False
        self._agent_lock = threading.RLock()
        self._request_lock = threading.Lock()
        self._requests = deque()
        self._voice_generation = 0
        self._talk_source = None
        self._talk_release = threading.Event()
        self._talk_cancel = threading.Event()
        self._wake_generation = 0
        self._speaker_ready_at = 0.0
        self._recent_spoken = ''
        self._enabled = config.assistant_enabled
        self._state = AssistantState.IDLE if config.assistant_enabled else AssistantState.DISABLED
        self._conversation_active = False
        self._conversation_deadline = 0.0
        self._conversation_turns_left = 0
        self._conversation_source = ''
        if self._enabled and self.config.wake_word_enabled:
            self._start_wake_word_listener()

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def private_brain(self):
        return self.agent.private_brain

    def ask_private(self, project: str, question: str) -> str:
        # The regular pipeline emits transcripts and answers to the shared workspace.
        return self.agent.process_private(project, question)

    def shutdown(self) -> None:
        self._enabled = False
        self._voice_generation += 1
        self._end_conversation_session()
        self._stop_wake_word_listener()

    def reload_runtime_config(self) -> None:
        self._voice_generation += 1
        self._end_conversation_session()
        self.whisper.model_name = self.config.stt_model_name
        self.whisper.silence_threshold = self.config.silence_threshold
        self.whisper.mic_name = self.config.mic_name
        self.whisper.language_mode = self.config.language_mode
        self.whisper.accent_assist_enabled = self.config.accent_assist_enabled
        self.whisper.backend = self.config.stt_backend
        self.whisper.whisper_cpp_path = self.config.whisper_cpp_path
        self.whisper.command_min_seconds = self.config.command_min_seconds
        self.whisper.command_preroll_seconds = self.config.command_preroll_seconds
        self.whisper._model = None
        self.tools.config = self.config
        self.agent.config = self.config
        self.agent.reload_config()
        self.speaker.config = self.config
        self.wake_listener.threshold = self.config.wake_word_threshold
        self.wake_listener.mic_name = self.config.mic_name
        self.wake_listener.vad_threshold = self.config.wake_vad_threshold
        self.log_ready.emit(
            f'Runtime config reloaded. Mic: {self.config.mic_name} | '
            f'STT: {self.whisper.active_backend_label()} | Tone: {self.config.tone_mode}'
        )
        if self._enabled and self.config.wake_word_enabled and not self._busy:
            self._stop_wake_word_listener()
            self._start_wake_word_listener()

    def _ensure_custom_aliases_file(self) -> None:
        self.aliases_path.parent.mkdir(parents=True, exist_ok=True)
        if self.aliases_path.exists():
            return
        alias_seed = {
            'krome': 'chrome',
            'crome': 'chrome',
            'spotifai': 'spotify',
            'you tube': 'youtube',
            'git hub': 'github',
            'g mail': 'gmail',
            'chat gpt': 'chatgpt',
            'jarvice': 'jarvis',
            'wake up services': 'wake up jarvis',
        }
        try:
            self.aliases_path.write_text(json.dumps(alias_seed, ensure_ascii=False, indent=2), encoding='utf-8')
        except OSError:
            pass

    def _configured_wake_phrases(self) -> list[str]:
        raw = self.config.wake_phrases or 'Hey Jarvis'
        phrases = [part.strip() for part in raw.split(',') if part.strip()]
        return phrases or ['Hey Jarvis']

    def set_enabled(self, enabled: bool) -> None:
        if enabled != self._enabled:
            self._voice_generation += 1
        self._enabled = enabled
        self.config.assistant_enabled = enabled
        if not enabled:
            self._end_conversation_session()
        self._set_state(AssistantState.IDLE if enabled else AssistantState.DISABLED)
        if enabled and self.config.wake_word_enabled:
            self._start_wake_word_listener()
        else:
            self._stop_wake_word_listener()
        self.log_ready.emit('Assistant started.' if enabled else 'Assistant stopped.')

    def toggle_voice(self) -> None:
        self.config.voice_enabled = not self.config.voice_enabled
        self.log_ready.emit('Voice enabled.' if self.config.voice_enabled else 'Voice muted.')

    def toggle_wake_word(self) -> None:
        self.config.wake_word_enabled = not self.config.wake_word_enabled
        if self.config.wake_word_enabled and self._enabled:
            self._start_wake_word_listener()
            self.log_ready.emit('Wake word enabled.')
        else:
            if self._conversation_source == 'wake':
                self._voice_generation += 1
                self._end_conversation_session()
            self._stop_wake_word_listener()
            self.log_ready.emit('Wake word disabled.')

    def process_user_text(self, text: str) -> None:
        if not self._enabled:
            self.log_ready.emit('Assistant is disabled.')
            return
        if text.strip():
            self._submit_request(self._run_pipeline, text.strip(), queue_if_busy=True)

    def handle_talk(self, source: str, action: str) -> None:
        if self._talk_source == source:
            if action == 'cancel' and not self._talk_release.is_set():
                self._talk_cancel.set()
            if action == 'release' or (action == 'press' and source != 'keyboard' and self.config.toggle_to_talk):
                self._talk_release.set()
            return
        if (action != 'press' or not self._enabled or self._talk_source is not None
                or (self._busy and self._state != AssistantState.SPEAKING)):
            return
        self._talk_source = source
        self._talk_release.clear()
        self._talk_cancel.clear()
        self.interrupt_current_reply('Microphone requested.')
        self._submit_request(self._capture_then_process_voice, False, self._voice_generation, time.monotonic(),
                             True, queue_if_busy=True)

    def test_voice(self, text: str = 'Jarvis voice test. Audio output is working.') -> None:
        self._submit_request(self._run_voice_test, text)

    def announce(self, text: str) -> None:
        if self._enabled:
            self._submit_request(self._run_voice_test, text, queue_if_busy=True)

    def test_microphone(self) -> None:
        if not self._enabled:
            self.log_ready.emit('Assistant is disabled.')
            return
        self._submit_request(self._run_microphone_test)

    def _submit_request(self, run, *args, queue_if_busy=False) -> None:
        with self._request_lock:
            if self._busy:
                if queue_if_busy:
                    request = (run, args)
                    if run != self._capture_then_process_voice or not any(
                            pending == run and params[1] == args[1] for pending, params in self._requests):
                        self._requests.append(request)
                    self.log_ready.emit('Follow-up queued.')
                else:
                    self.log_ready.emit('JARVIS is already busy.')
                return
            self._busy = True
        threading.Thread(target=self._run_requests, args=(run, args), daemon=True).start()

    def _run_requests(self, run, args) -> None:
        self._stop_wake_word_listener()
        while True:
            try:
                run(*args)
            except Exception as exc:
                self._set_state(AssistantState.ERROR)
                self.error_raised.emit(str(exc))
            with self._request_lock:
                if not self._requests:
                    self._busy = False
                    break
                run, args = self._requests.popleft()
        time.sleep(max(0.0, self._speaker_ready_at - time.monotonic()))
        self._start_wake_word_listener()


    def interrupt_current_reply(self, reason: str = 'Explicit stop requested.') -> bool:
        """Stop playback for an explicit interruption."""
        if self._state != AssistantState.SPEAKING:
            return False
        backend_message = self.speaker.stop(force=True)
        self.log_ready.emit(reason)
        self.log_ready.emit(backend_message)
        return True

    def _start_wake_word_listener(self) -> None:
        if not self.config.wake_word_enabled or not self._enabled or self._busy:
            return
        if self.wake_listener.running:
            return
        self.wake_listener.threshold = self.config.wake_word_threshold
        self.wake_listener.mic_name = self.config.mic_name
        self.wake_listener.vad_threshold = self.config.wake_vad_threshold
        generation = self._wake_generation
        phrases = ', '.join(self._configured_wake_phrases())
        self.log_ready.emit(f'Wake runtime armed. Preferred phrases: {phrases}.')
        if len(self._configured_wake_phrases()) > 1:
            self.log_ready.emit('Primary hotword detection is still strongest on “Hey Jarvis”. Extra phrases are groundwork for later tuning.')
        self.wake_listener.start(lambda event: self._on_wake_word_detected(event, generation), self.log_ready.emit)

    def _stop_wake_word_listener(self) -> None:
        self._wake_generation += 1
        if self.wake_listener.running:
            self.wake_listener.stop()

    def _conversation_enabled(self) -> bool:
        return bool(self.config.conversation_mode_enabled)

    def _begin_conversation_session(self, source: str) -> None:
        if not self._conversation_enabled():
            return
        self._conversation_active = True
        self._conversation_source = source
        self._conversation_deadline = time.monotonic() + max(10.0, float(self.config.conversation_timeout_seconds))
        self._conversation_turns_left = max(1, int(self.config.conversation_followup_max_turns))
        self.log_ready.emit(
            f'Conversation mode active for {int(self.config.conversation_timeout_seconds)} seconds '
            f'with up to {self._conversation_turns_left} follow-up turn(s).'
        )

    def _refresh_conversation_session(self) -> None:
        if not self._conversation_active:
            return
        self._conversation_deadline = time.monotonic() + max(10.0, float(self.config.conversation_timeout_seconds))

    def _end_conversation_session(self, reason: str | None = None) -> None:
        was_active = self._conversation_active
        self._conversation_active = False
        self._conversation_deadline = 0.0
        self._conversation_turns_left = 0
        self._conversation_source = ''
        if was_active and reason:
            self.log_ready.emit(reason)

    def _conversation_should_continue(self) -> bool:
        if not self._conversation_active:
            return False
        if time.monotonic() >= self._conversation_deadline:
            return False
        if self._conversation_turns_left <= 0:
            return False
        return self._enabled

    def _capture_max_seconds(self) -> float:
        if not self._conversation_active:
            return max(self.config.command_min_seconds + 0.5, self.config.command_max_seconds)
        remaining = max(1.5, self._conversation_deadline - time.monotonic())
        return min(self.config.command_max_seconds, remaining)

    def _is_stop_listening_phrase(self, transcript: str) -> bool:
        lowered = transcript.strip().lower()
        if not lowered:
            return False
        return bool(STOP_LISTENING_RE.fullmatch(lowered.strip(' .,!?:;…')))

    def _idle_acknowledgement(self) -> str:
        return 'Going back to standby, sir.' if self.config.tone_mode == 'Respectful' else 'Going back to standby.'

    def _miss_acknowledgement(self) -> str:
        return 'Sir, I did not catch that.' if self.config.tone_mode == 'Respectful' else "I didn't catch that."

    def _on_wake_word_detected(self, event: WakeWordEvent, generation: int) -> None:
        if (generation != self._wake_generation or not self.config.wake_word_enabled
                or not self._enabled or self._busy or event.detected_at < self._speaker_ready_at
                or not 0 <= time.monotonic() - event.detected_at < 2):
            return
        self.log_ready.emit(f'Wake word detected ({event.score:.2f}). Listening now.')
        self._submit_request(self._capture_then_process_voice, True, self._voice_generation, event.detected_at)

    def _play_wake_beep(self, short: bool = False) -> None:
        try:
            import winsound

            winsound.Beep(740, 100 if short else 120)
            if not short:
                winsound.Beep(980, 140)
                winsound.Beep(1220, 160)
        except Exception:
            try:
                from PySide6.QtWidgets import QApplication
                QApplication.beep()
            except Exception:
                pass

    def _voice_invalid(self, generation: int) -> bool:
        return not self._enabled or generation != self._voice_generation

    @staticmethod
    def _speech_words(text: str) -> list[str]:
        return re.findall(r"[^\W_]+", text.casefold())

    def _capture_voice_text(self, prompt_message: str, generation: int, manual: bool = False) -> str:
        time.sleep(max(0.0, self._speaker_ready_at - time.monotonic()))
        cancelled = lambda: self._voice_invalid(generation) or (manual and self._talk_cancel.is_set())
        if cancelled() or (manual and self._talk_release.is_set()):
            return ''
        if manual:
            self._play_wake_beep(short=True)
            time.sleep(0.20)
            if cancelled() or self._talk_release.is_set():
                return ''
        self._set_state(AssistantState.LISTENING)
        self.log_ready.emit(prompt_message)
        decode_started = None

        def on_decode():
            nonlocal decode_started
            decode_started = time.monotonic()
            self._set_state(AssistantState.TRANSCRIBING)

        transcript = self.whisper.transcribe_microphone_command(
            max_seconds=self._capture_max_seconds(),
            silence_seconds=self.config.command_silence_seconds,
            threshold=self.config.silence_threshold,
            cancelled=cancelled,
            on_decode=on_decode,
            released=self._talk_release.is_set if manual else None,
        )
        if decode_started is not None and time.monotonic() - decode_started >= self.VOICE_DECODE_MAX_AGE:
            self.log_ready.emit('Discarded a voice result that arrived after the recognition deadline.')
            return ''
        transcript = WAKEWORD_PREFIX_RE.sub('', transcript, count=1).strip()
        words = self._speech_words(transcript)
        if cancelled() or not words or len(transcript) > 512:
            return ''
        if time.monotonic() < self._speaker_ready_at + 18:
            candidate = ' '.join(words)
            spoken_words = self._speech_words(self._recent_spoken)
            spoken = ' '.join(spoken_words)
            match = SequenceMatcher(None, words, spoken_words, autojunk=False).find_longest_match()
            if (candidate == spoken or (len(words) >= 3 and f' {candidate} ' in f' {spoken} ')
                    or (len(words) >= 5 and match.size >= 0.8 * len(words))):
                self.log_ready.emit('Discarded a possible speaker echo.')
                return ''
        return transcript

    def _capture_then_process_voice(self, from_wake_word: bool, generation: int, requested_at: float,
                                    manual: bool = False) -> None:
        try:
            if self._voice_invalid(generation) or time.monotonic() - requested_at > (2 if from_wake_word else 10):
                self.log_ready.emit('Discarded a stale voice request.')
                return
            if from_wake_word:
                self._play_wake_beep()
                self._speaker_ready_at = max(self._speaker_ready_at, time.monotonic() + 0.20)
                self._begin_conversation_session('wake')
                prompt = 'Listening for your command...'
            else:
                prompt = f'Push-to-talk recording started on {self.config.mic_name}.'
            transcript = self._capture_voice_text(prompt, generation, manual=manual)
            if self._voice_invalid(generation):
                return
            if not transcript:
                self.log_ready.emit('No command was captured after listening.')
                if self.config.voice_enabled and not manual:
                    miss = self._miss_acknowledgement()
                    self.spoken_text_ready.emit(miss)
                    self._set_state(AssistantState.SPEAKING)
                    backend = self._play_voice(miss)
                    self.log_ready.emit(backend)
                self._set_state(AssistantState.IDLE if self._enabled else AssistantState.DISABLED)
                return
            if manual:
                self._talk_source = None
                manual = False
            if self._is_stop_listening_phrase(transcript):
                self._standby(transcript)
                return
            self.log_ready.emit(f'Voice accepted. STT backend: {self.whisper.active_backend_label()}')
            self._refresh_conversation_session()
            self._run_pipeline(transcript, voice=True)
            if from_wake_word:
                self._run_followup_loop(generation)
        except Exception as exc:
            self._set_state(AssistantState.ERROR)
            self.error_raised.emit(str(exc))
            self.log_ready.emit(f'Voice input error: {exc}')
        finally:
            if manual:
                self._talk_source = None
            self._end_conversation_session()
            if self._state != AssistantState.ERROR:
                self._set_state(AssistantState.IDLE if self._enabled else AssistantState.DISABLED)

    def _standby(self, transcript: str) -> None:
        self._voice_generation += 1
        self._end_conversation_session()
        ack = self._idle_acknowledgement()
        with self._agent_lock:
            turn = self.agent.memory.start(transcript)
            self.agent.memory.finish(turn, ack)
        self.conversation_changed.emit()
        self.transcript_ready.emit(transcript, self.agent.detect_language(transcript))
        self.response_ready.emit(ack, 'en')
        self._speak_reply(ack)

    def _run_followup_loop(self, generation: int) -> None:
        while self._conversation_should_continue() and not self._voice_invalid(generation):
            with self._request_lock:
                if self._requests:
                    break
            remaining = max(0, int(round(self._conversation_deadline - time.monotonic())))
            self.log_ready.emit(f'Conversation mode: listening for follow-up ({remaining}s left).')
            transcript = self._capture_voice_text('Conversation mode is active. Listening for your follow-up...', generation)
            if self._voice_invalid(generation) or not self._conversation_should_continue():
                break
            if not transcript:
                self.log_ready.emit('Conversation follow-up timed out.')
                break
            if self._is_stop_listening_phrase(transcript):
                self._standby(transcript)
                break
            self._conversation_turns_left -= 1
            self._refresh_conversation_session()
            self.log_ready.emit(f'Follow-up accepted. Turns left: {self._conversation_turns_left}')
            self._run_pipeline(transcript, voice=True)

    def _run_microphone_test(self) -> None:
        try:
            self._set_state(AssistantState.LISTENING)
            self.log_ready.emit(f'Microphone test started on {self.config.mic_name}. Speak now.')
            transcript = self._capture_voice_text('Microphone test. Speak now.', self._voice_generation)
            if transcript:
                response = 'Sir, microphone test completed.' if self.config.tone_mode == 'Respectful' else 'Microphone test completed.'
                spoken = 'Sir, microphone looks good.' if self.config.tone_mode == 'Respectful' else 'Microphone looks good.'
                self.log_ready.emit(response)
                self.spoken_text_ready.emit(spoken)
                self._set_state(AssistantState.SPEAKING)
                backend = self._play_voice(spoken)
                self.log_ready.emit(backend)
            else:
                response = 'Sir, microphone test heard nothing.' if self.config.tone_mode == 'Respectful' else 'Microphone test heard nothing.'
                spoken = "Sir, I could not hear anything from the microphone." if self.config.tone_mode == 'Respectful' else "I couldn't hear anything from the microphone."
                self.log_ready.emit(response)
                self.log_ready.emit('Mic test heard nothing.')
                if self.config.voice_enabled:
                    self.spoken_text_ready.emit(spoken)
                    self._set_state(AssistantState.SPEAKING)
                    backend = self._play_voice(spoken)
                    self.log_ready.emit(backend)
        except Exception as exc:
            self._set_state(AssistantState.ERROR)
            self.error_raised.emit(str(exc))
            self.log_ready.emit(f'Microphone test failed: {exc}')
        finally:
            self._set_state(AssistantState.IDLE if self._enabled else AssistantState.DISABLED)

    def _run_voice_test(self, text: str) -> None:
        try:
            self.spoken_text_ready.emit(text)
            self._set_state(AssistantState.SPEAKING)
            backend = self._play_voice(text)
            self.log_ready.emit(backend)
            if backend.startswith('TTS failed'):
                self.error_raised.emit(backend)
        finally:
            self._set_state(AssistantState.IDLE if self._enabled else AssistantState.DISABLED)

    def _play_voice(self, text: str) -> str:
        play = self.config.voice_enabled and bool(text.strip())
        try:
            return self.speaker.speak(text)
        finally:
            if play:
                self._recent_spoken = text
                self._speaker_ready_at = time.monotonic() + 0.35

    def _speak_reply(self, text: str) -> None:
        self.spoken_text_ready.emit(text)
        self._set_state(AssistantState.SPEAKING)
        backend = self._play_voice(text)
        self.log_ready.emit(backend if self.config.voice_enabled else 'Voice reply skipped.')
        if backend.startswith('TTS failed'):
            self.error_raised.emit(backend)
        self._set_state(AssistantState.IDLE if self._enabled else AssistantState.DISABLED)

    def _run_pipeline(self, text: str, *, voice: bool = False) -> None:
        try:
            language = self.agent.detect_language(text)
            self._set_state(AssistantState.TRANSCRIBING)
            self.transcript_ready.emit(text, language)

            self._set_state(AssistantState.THINKING)
            resource_state = self.resource_governor.snapshot()
            if resource_state.state in {"protected", "pause"}:
                # V28 protects the machine by reducing background fan-out, but it never
                # rejects the user's foreground conversation merely because VRAM is high.
                self.log_ready.emit(resource_state.reason)
            with self._agent_lock:
                reply = self.agent.process(text, voice=voice, on_start=self.conversation_changed.emit,
                                           on_preview=self.conversation_preview.emit)
            self.conversation_changed.emit()
            self.log_ready.emit(f'Intent: {reply.intent}')
            if reply.provider:
                self.log_ready.emit(f'AI provider: {reply.provider}')
            for tool_name in reply.tool_trace:
                self.log_ready.emit(f'Agent tool: {tool_name}')

            self.response_ready.emit(reply.gui_text, reply.user_language)
            self._speak_reply(reply.spoken_text)
        except Exception as exc:
            self._set_state(AssistantState.ERROR)
            self.error_raised.emit(str(exc))
            self.log_ready.emit(f'Error: {exc}')

    def process_remote_text(self, text: str, source: str = "phone") -> dict:
        """Run a trusted remote turn and return the answer to the phone.

        The desktop speaker is intentionally not used; the Android client may speak
        the returned text locally. Shared agent memory keeps phone/PC context aligned.
        """
        clean = (text or "").strip()
        if not clean:
            return {"ok": False, "error": "Question is empty."}
        try:
            language = self.agent.detect_language(clean)
            self.log_ready.emit(f"Remote JARVIS request received from {source}.")
            with self._agent_lock:
                reply = self.agent.process(clean, workstation=False, on_start=self.conversation_changed.emit)
            self.conversation_changed.emit()
            self.transcript_ready.emit(f"[PHONE] {clean}", language)
            self.response_ready.emit(reply.gui_text, reply.user_language)
            return {"ok": True, "text": reply.gui_text, "spoken_text": reply.spoken_text,
                    "language": reply.user_language, "intent": reply.intent,
                    "provider": reply.provider, "tool_trace": list(reply.tool_trace)}
        except Exception as exc:
            self.log_ready.emit(f"Remote JARVIS request failed: {exc}")
            return {"ok": False, "error": str(exc)}

    def clear_conversation_memory(self) -> None:
        self.agent.clear_memory()
        self.conversation_changed.emit()

    def ai_provider_status(self) -> str:
        return self.agent.provider_status()

    def _set_state(self, state: AssistantState) -> None:
        self._state = state
        self.state_changed.emit(state.value)
