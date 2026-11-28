"""Run Librosa on a mastered local WAV in the selected media environment."""
import json
from pathlib import Path
import sys


def analyse(path):
    import librosa
    import numpy as np

    samples, sr = librosa.load(path, sr=22050, mono=True)
    tempo, frames = librosa.beat.beat_track(y=samples, sr=sr)
    return {'bpm': round(float(np.asarray(tempo).reshape(-1)[0]), 2), 'beat_count': len(frames)}


if __name__ == '__main__':
    print(json.dumps(analyse(Path(sys.argv[1]))))
