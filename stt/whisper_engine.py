from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import wave
from difflib import SequenceMatcher
from pathlib import Path
from typing import Iterable

from core.audio_utils import resolve_input_device


class WhisperEngine:
    """Local microphone recorder + transcription wrapper.

    Supports two backends:
    - faster-whisper (Python)
    - whisper.cpp (external executable)
    """

    COMMAND_VOCABULARY = [
        'jarvis', 'open', 'close', 'launch', 'run', 'search', 'google', 'youtube', 'gmail', 'github',
        'chatgpt', 'whatsapp', 'chrome', 'spotify', 'notepad', 'calculator', 'explorer', 'edge', 'discord',
        'vscode', 'desktop', 'downloads', 'documents', 'pictures', 'music', 'videos', 'time', 'date',
        'status', 'system', 'calculate', 'note', 'lock', 'computer', 'files', 'folder', 'web',
        'פתח', 'סגור', 'חפש', 'גוגל', 'יוטיוב', 'כרום', 'ספוטיפיי', 'הורדות', 'מסמכים', 'שעה', 'תאריך',
        'מחשב', 'מחשבון', 'נעילה', 'נעל', 'הערה', 'קבצים',
    ]

    DEFAULT_CUSTOM_ALIASES = {
        'krome': 'chrome',
        'crome': 'chrome',
        'chrom': 'chrome',
        'spotifai': 'spotify',
        'spotifi': 'spotify',
        'you tube': 'youtube',
        'g mail': 'gmail',
        'git hub': 'github',
        'chat gpt': 'chatgpt',
        'chat gp t': 'chatgpt',
        'jarvice': 'jarvis',
        'jarviss': 'jarvis',
        'jarvish': 'jarvis',
        'jervis': 'jarvis',
        'ג רוויס': 'ג׳רוויס',
        'גרביס': 'ג׳רוויס',
        'גירוויס': 'ג׳רוויס',
        'קרום': 'כרום',
        'ספוטיפי': 'ספוטיפיי',
        'יוטוב': 'יוטיוב',
        'גיט האב': 'github',
        'צאט גי פי טי': 'chatgpt',
    }

    def __init__(
        self,
        model_name: str = 'medium',
        silence_threshold: float = 0.009,
        mic_name: str = 'Default',
        language_mode: str = 'Auto',
        accent_assist_enabled: bool = True,
        aliases_path: str | Path | None = None,
        backend: str = 'Auto',
        whisper_cpp_path: str | Path | None = None,
        base_dir: str | Path | None = None,
    ):
        self.model_name = model_name
        self.silence_threshold = silence_threshold
        self.mic_name = mic_name
        self.language_mode = language_mode
        self.accent_assist_enabled = accent_assist_enabled
        self.command_min_seconds = 1.8
        self.command_preroll_seconds = 0.45
        self.aliases_path = Path(aliases_path) if aliases_path else None
        self.backend = backend
        self.whisper_cpp_path = str(whisper_cpp_path or '').strip()
        self.base_dir = Path(base_dir) if base_dir else None
        self._model = None
        self._backend = None
        self._force_cpu = False

    def transcribe_microphone_command(
        self,
        max_seconds: float = 9.0,
        silence_seconds: float = 1.4,
        threshold: float | None = None,
        cancelled=None,
        on_decode=None,
        released=None,
    ) -> str:
        wav_path = self.record_command(max_seconds=max_seconds, silence_seconds=silence_seconds,
                                       threshold=threshold, cancelled=cancelled, released=released)
        if wav_path is None:
            return ''
        try:
            if cancelled and cancelled():
                return ''
            if on_decode:
                on_decode()
            return self.transcribe(str(wav_path), command_mode=True)
        finally:
            wav_path.unlink(missing_ok=True)

    def record_command(
        self,
        max_seconds: float = 9.0,
        silence_seconds: float = 1.4,
        threshold: float | None = None,
        cancelled=None,
        released=None,
    ) -> Path | None:
        import numpy as np
        import sounddevice as sd

        silence_threshold = self.silence_threshold if threshold is None else threshold
        sample_rate = 16000
        blocksize = 1600
        block_seconds = blocksize / sample_rate
        min_seconds = max(1.0, float(getattr(self, "command_min_seconds", 1.8)))
        preroll_seconds = max(0.1, float(getattr(self, "command_preroll_seconds", 0.45)))
        silence_blocks = max(2, int(silence_seconds / block_seconds))
        min_blocks = max(1, int(min_seconds / block_seconds))
        max_blocks = max(min_blocks + 3, int(max_seconds / block_seconds))
        start_timeout_blocks = int(5.0 / block_seconds)
        preroll_blocks = max(2, int(preroll_seconds / block_seconds))
        device = resolve_input_device(self.mic_name)
        if released is not None and released():
            return None

        def finish_capture(frames):
            if not frames:
                return None
            audio = np.concatenate(frames, axis=0)
            if not self.has_speech(audio):
                return None
            with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as tmp:
                tmp_path = Path(tmp.name)
            try:
                with wave.open(str(tmp_path), 'wb') as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(sample_rate)
                    wf.writeframes(audio.tobytes())
            except Exception:
                tmp_path.unlink(missing_ok=True)
                raise
            return tmp_path

        if released is not None:
            frames = []
            with sd.InputStream(samplerate=sample_rate, channels=1, dtype='int16', blocksize=blocksize, device=device) as stream:
                for _ in range(min(max_blocks, 300)):
                    if cancelled and cancelled():
                        return None
                    if released():
                        break
                    data, overflow = stream.read(blocksize)
                    if overflow:
                        return None
                    frames.append(data.copy())
            return finish_capture(frames) if released() else None

        frames: list[np.ndarray] = []
        speech_started = False
        silent_after_speech = 0
        lead_in: list[np.ndarray] = []

        with sd.InputStream(samplerate=sample_rate, channels=1, dtype='int16', blocksize=blocksize, device=device) as stream:
            for index in range(start_timeout_blocks + max_blocks):
                if cancelled and cancelled():
                    return None
                data, overflow = stream.read(blocksize)
                if overflow:
                    return None
                chunk = data.copy()
                normalized = chunk.astype('float32') / 32768.0
                rms = float((normalized ** 2).mean() ** 0.5)

                if not speech_started:
                    lead_in.append(chunk)
                    if len(lead_in) > preroll_blocks:
                        lead_in.pop(0)

                if rms >= silence_threshold:
                    if not speech_started:
                        speech_started = True
                        frames.extend(lead_in)
                    else:
                        frames.append(chunk)
                    silent_after_speech = 0
                else:
                    if speech_started:
                        frames.append(chunk)
                        silent_after_speech += 1
                        if len(frames) >= min_blocks and silent_after_speech >= silence_blocks:
                            break
                    elif index + 1 >= start_timeout_blocks:
                        break
                if speech_started and len(frames) >= max_blocks:
                    break

        return finish_capture(frames)

    @staticmethod
    def has_speech(pcm) -> bool:
        from faster_whisper.vad import get_speech_timestamps

        audio = pcm.reshape(-1).astype('float32') / 32768.0
        return bool(get_speech_timestamps(audio, min_speech_duration_ms=240, speech_pad_ms=0))

    def transcribe(self, audio_path: str, command_mode: bool = False) -> str:
        backend = self._choose_backend()
        if backend == 'whisper.cpp':
            text = self._transcribe_whisper_cpp(audio_path, command_mode=command_mode)
        else:
            text = self._transcribe_faster_whisper(audio_path, command_mode=command_mode)
        self._backend = backend
        return self._repair_transcript(text, command_mode=command_mode)

    def _choose_backend(self) -> str:
        forced = (self.backend or 'Auto').strip().lower()
        if forced == 'whisper.cpp':
            return 'whisper.cpp'
        if forced == 'faster-whisper':
            return 'faster-whisper'
        return 'whisper.cpp' if self._find_whisper_cpp_executable() else 'faster-whisper'

    def _build_transcribe_kwargs(self, command_mode: bool) -> dict:
        kwargs = {
            'beam_size': 5 if self.accent_assist_enabled else 3,
            'vad_filter': True,
            'vad_parameters': {'min_silence_duration_ms': 700, 'speech_pad_ms': 350},
            'condition_on_previous_text': False,
            'temperature': 0.0,
        }
        if self.language_mode == 'English':
            kwargs['language'] = 'en'
        elif self.language_mode == 'Hebrew':
            kwargs['language'] = 'he'
        return kwargs

    def _transcribe_faster_whisper(self, audio_path: str, command_mode: bool) -> str:
        model = self._get_model()
        kwargs = self._build_transcribe_kwargs(command_mode=command_mode)
        try:
            segments, _info = model.transcribe(audio_path, **kwargs)
            return ' '.join(segment.text.strip() for segment in segments).strip()
        except Exception as exc:
            # On Windows, CTranslate2 can instantiate the CUDA model and only
            # discover a missing cublas/cudnn DLL when transcription actually
            # starts. Fall back to CPU automatically instead of killing the
            # conversation with a CUDA runtime error.
            message = str(exc).lower()
            cuda_problem = any(token in message for token in ('cublas', 'cudnn', 'cuda', 'gpu'))
            if not self._force_cpu and (self._backend == 'faster-whisper:cuda' or cuda_problem):
                self._force_cpu = True
                self._model = None
                cpu_model = self._get_model()
                segments, _info = cpu_model.transcribe(audio_path, **kwargs)
                return ' '.join(segment.text.strip() for segment in segments).strip()
            raise

    def _transcribe_whisper_cpp(self, audio_path: str, command_mode: bool) -> str:
        exe = self._find_whisper_cpp_executable()
        if not exe:
            raise RuntimeError(
                'whisper.cpp backend selected, but no whisper.cpp executable was found. '
                'Run scripts/setup_whisper_cpp_cpu.ps1 or switch back to faster-whisper.'
            )
        model_file = self._find_whisper_cpp_model()
        if not model_file:
            raise RuntimeError(
                f'whisper.cpp backend selected, but no model file was found for {self.model_name}. '
                'Run scripts/setup_whisper_cpp_cpu.ps1 to build/download them, or switch back to faster-whisper.'
            )
        with tempfile.TemporaryDirectory(prefix='jarvis-stt-') as folder:
            out_base = Path(folder) / 'transcript'
            out_txt = out_base.with_suffix('.txt')
            cmd = [str(exe), '-m', str(model_file), '-f', str(audio_path), '-otxt', '-of', str(out_base), '-nt',
                   '-l', self._language_arg() or 'auto', '-t', str(max(4, (os.cpu_count() or 8) - 2))]
            if command_mode:
                cmd.extend(['-mc', '0'])
            creationflags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
            subprocess.run(cmd, check=True, capture_output=True, text=True, creationflags=creationflags)
            return self._clean_whisper_cpp_text(out_txt.read_text(encoding='utf-8', errors='ignore')) if out_txt.exists() else ''


    def _clean_whisper_cpp_text(self, text: str) -> str:
        cleaned_lines: list[str] = []
        for raw_line in text.splitlines():
            line = raw_line.strip().replace('﻿', '')
            if not line:
                continue
            if line.startswith('- '):
                line = line[2:].strip()
            if line in {'-', '—', '…', '...'}:
                continue
            cleaned_lines.append(line)
        cleaned = ' '.join(cleaned_lines).strip()
        return cleaned

    def _language_arg(self) -> str | None:
        if self.language_mode == 'English':
            return 'en'
        if self.language_mode == 'Hebrew':
            return 'he'
        return None

    def _find_whisper_cpp_executable(self) -> Path | None:
        candidates = []
        if self.whisper_cpp_path:
            candidates.append(Path(self.whisper_cpp_path))
        if self.base_dir:
            candidates.extend([
                self.base_dir / 'third_party' / 'whisper.cpp' / 'build' / 'bin' / 'Release' / 'whisper-cli.exe',
                self.base_dir / 'third_party' / 'whisper.cpp' / 'build' / 'bin' / 'Release' / 'main.exe',
                self.base_dir / 'third_party' / 'whisper.cpp' / 'build' / 'bin' / 'whisper-cli.exe',
                self.base_dir / 'third_party' / 'whisper.cpp' / 'build' / 'bin' / 'main.exe',
                self.base_dir / 'third_party' / 'whisper.cpp' / 'whisper-cli.exe',
                self.base_dir / 'third_party' / 'whisper.cpp' / 'main.exe',
            ])
        which_cli = shutil.which('whisper-cli')
        which_main = shutil.which('main')
        if which_cli:
            candidates.append(Path(which_cli))
        if which_main:
            candidates.append(Path(which_main))
        for path in candidates:
            if path and path.exists():
                return path
        return None

    def _find_whisper_cpp_model(self) -> Path | None:
        if not self.base_dir:
            return None
        normalized = self.model_name.lower().strip()
        aliases = [normalized]
        if normalized == 'tiny':
            aliases.extend(['tiny.en'])
        elif normalized == 'base':
            aliases.extend(['base.en'])
        elif normalized == 'small':
            aliases.extend(['small.en'])
        elif normalized == 'medium':
            aliases.extend(['medium.en'])
        model_dir = self.base_dir / 'third_party' / 'whisper.cpp' / 'models'
        candidates = []
        for alias in aliases:
            candidates.extend([
                model_dir / f'ggml-{alias}.bin',
                model_dir / f'ggml-{alias}.bin',
            ])
        # Prefer multilingual file when Hebrew is selected
        if self.language_mode == 'Hebrew':
            multilingual = model_dir / f'ggml-{normalized}.bin'
            if multilingual.exists():
                return multilingual
        for path in candidates:
            if path.exists():
                return path
        # last-resort scan
        if model_dir.exists():
            for name in [f'ggml-{normalized}.bin', 'ggml-medium.bin', 'ggml-small.bin', 'ggml-base.bin']:
                candidate = model_dir / name
                if candidate.exists():
                    return candidate
        return None

    def active_backend_label(self) -> str:
        return self._backend or self._choose_backend()

    def _repair_transcript(self, text: str, command_mode: bool) -> str:
        repaired = self._normalize_whitespace(text)
        repaired = repaired.replace('’', "'").replace('`', "'")
        if repaired in {'-', '—', '…', '...'}:
            return ''
        if not repaired or not self.accent_assist_enabled:
            return repaired

        lowered = repaired.lower()
        for source, target in self._iter_alias_map():
            pattern = re.compile(rf'(?<!\w){re.escape(source)}(?!\w)', re.IGNORECASE)
            lowered = pattern.sub(target, lowered)

        # Only fuzzy-repair short explicit action commands.  General research
        # speech must remain intact; v23 could accidentally coerce normal words
        # toward the small desktop-command vocabulary.
        if command_mode and self._looks_like_action_command(lowered):
            if not re.search(r'[֐-׿]', lowered):
                lowered = self._fuzzy_repair_english_command(lowered)
            else:
                lowered = self._repair_hebrew_command(lowered)

        return self._normalize_whitespace(lowered)

    @staticmethod
    def _looks_like_action_command(text: str) -> bool:
        cleaned = text.strip().lower()
        if not cleaned:
            return False
        english = (
            'open ', 'close ', 'launch ', 'run ', 'start ', 'stop ', 'search ',
            'go to ', 'navigate ', 'show me ', 'bring up ', 'lock ', 'create note',
        )
        hebrew = ('פתח ', 'סגור ', 'הפעל ', 'חפש ', 'תראה ', 'הצג ', 'נעל ', 'כתוב הערה')
        return cleaned.startswith(english + hebrew)

    def _repair_hebrew_command(self, text: str) -> str:
        replacements = {
            'קרום': 'כרום',
            'גוגל כרום': 'כרום',
            'ספוטיפי': 'ספוטיפיי',
            'ספוטיפייי': 'ספוטיפיי',
            'יוטוב': 'יוטיוב',
            'יוטיובי': 'יוטיוב',
            'הורדה': 'הורדות',
            'מסמך': 'מסמכים',
            'תפתח לי': 'פתח',
            'תסגור לי': 'סגור',
            'תנעל לי': 'נעל',
            'מה השאות': 'מה השעה',
            'מה תאריך': 'מה התאריך',
        }
        for bad, good in replacements.items():
            text = text.replace(bad, good)
        return text

    def _fuzzy_repair_english_command(self, text: str) -> str:
        tokens = re.findall(r"[a-zA-Z']+|[^a-zA-Z']+", text)
        repaired_tokens: list[str] = []
        for token in tokens:
            if not re.fullmatch(r"[a-zA-Z']+", token):
                repaired_tokens.append(token)
                continue
            lowered = token.lower()
            if len(lowered) <= 2:
                repaired_tokens.append(lowered)
                continue
            best = self._best_match(lowered, self.COMMAND_VOCABULARY)
            if best and self._similarity(lowered, best) >= 0.84:
                repaired_tokens.append(best)
            else:
                repaired_tokens.append(lowered)
        repaired = ''.join(repaired_tokens)
        return repaired.replace('you tube', 'youtube').replace('g mail', 'gmail').replace('git hub', 'github')

    def _best_match(self, token: str, vocabulary: Iterable[str]) -> str | None:
        best_word = None
        best_score = 0.0
        for word in vocabulary:
            score = self._similarity(token, word)
            if score > best_score:
                best_score = score
                best_word = word
        return best_word

    @staticmethod
    def _similarity(a: str, b: str) -> float:
        return SequenceMatcher(None, a, b).ratio()

    @staticmethod
    def _normalize_whitespace(text: str) -> str:
        return re.sub(r'\s+', ' ', text).strip()

    def _iter_alias_map(self) -> list[tuple[str, str]]:
        alias_map = dict(self.DEFAULT_CUSTOM_ALIASES)
        if self.aliases_path and self.aliases_path.exists():
            try:
                data = json.loads(self.aliases_path.read_text(encoding='utf-8'))
                if isinstance(data, dict):
                    for key, value in data.items():
                        if isinstance(key, str) and isinstance(value, str) and key.strip() and value.strip():
                            alias_map[key.strip().lower()] = value.strip().lower()
            except (OSError, json.JSONDecodeError):
                pass
        return sorted(alias_map.items(), key=lambda item: len(item[0]), reverse=True)

    def _get_model(self):
        if self._model is not None:
            return self._model

        from faster_whisper import WhisperModel

        if not self._force_cpu:
            try:
                self._model = WhisperModel(self.model_name, device='cuda', compute_type='int8_float16')
                self._backend = 'faster-whisper:cuda'
                return self._model
            except Exception:
                self._force_cpu = True

        self._model = WhisperModel(self.model_name, device='cpu', compute_type='int8')
        self._backend = 'faster-whisper:cpu'
        return self._model
