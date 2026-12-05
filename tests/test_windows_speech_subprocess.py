from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from core.config import AppConfig
from tts.speaker import Speaker


class SpeechSubprocessTests(unittest.TestCase):
    def test_sapi_launch_is_hidden_and_preserves_nonzero_exit(self):
        speaker = Speaker(AppConfig())
        process = Mock()
        process.wait.return_value = 3
        with (patch('tts.speaker.shutil.which', return_value='powershell.exe'),
              patch('tts.speaker.subprocess.Popen', return_value=process) as launch):
            with self.assertRaisesRegex(RuntimeError, 'exited with code 3'):
                speaker._speak_with_windows_sapi("JARVIS's audio check.")
        self.assertEqual(launch.call_args.kwargs['creationflags'], getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        self.assertIsNone(speaker._current_process)

    def test_piper_launch_is_hidden_without_changing_audio_input_or_playback(self):
        with TemporaryDirectory() as folder:
            model = Path(folder) / 'stub.onnx'
            model.touch()
            speaker = Speaker(AppConfig(piper_model_path=str(model)))
            process = Mock(returncode=0)
            with (patch('tts.speaker.shutil.which', return_value='piper.exe'),
                  patch('tts.speaker.subprocess.Popen', return_value=process) as launch,
                  patch.object(speaker, '_play_wave', side_effect=lambda path: path.unlink()) as play):
                speaker._speak_with_piper('שלום')
            self.assertEqual(launch.call_args.kwargs['creationflags'], getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            process.communicate.assert_called_once_with(input='שלום'.encode('utf-8'))
            play.assert_called_once()
