"""Optional isolated CPU Kokoro ONNX narration."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import wave


ASSETS = {
    'kokoro-v1.0.int8.onnx': 'ae315a79b623f244700e4afb9246c46a26066782e049ba174bf3ba433970ee9c',
    'voices-v1.0.bin': 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d',
}


def speaker(root):
    directory = root / 'var' / 'reel-deps' / 'kokoro'
    executable = directory / 'runtime' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if not executable.is_file():
        raise ValueError('Install the isolated Kokoro environment in var/reel-deps/kokoro, or use Piper.')
    for name, digest in ASSETS.items():
        path = directory / name
        if not path.is_file():
            raise ValueError(f'Install the pinned Kokoro file {name} in the local Kokoro directory.')
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                raise ValueError(f'Kokoro file failed its published checksum: {name}.')

    def speak(text, output):
        from .reel_factory import execute
        with (output.parent / 'kokoro-input.txt').open('w', encoding='utf-8') as source:
            source.write(text)
        execute([executable, __file__, directory, source.name, output],
                output.parent / 'narration.log', 60)

    return speak


if __name__ == '__main__':
    from kokoro_onnx import Kokoro
    from numpy import clip

    folder, source, output = map(Path, sys.argv[1:])
    model = Kokoro(str(folder / 'kokoro-v1.0.int8.onnx'), str(folder / 'voices-v1.0.bin'))
    samples, rate = model.create(source.read_text(encoding='utf-8'), voice='af_heart', lang='en-us')
    with wave.open(str(output), 'wb') as audio:
        audio.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        audio.writeframes((clip(samples, -1, 1) * 32767).astype('<i2').tobytes())
