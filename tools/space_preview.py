"""Make short samplers from the Mote 3 ARM audition renders."""
from array import array
from pathlib import Path
import sys
import wave

from space_sounds import PRESETS, ADDITIONS

RATE = 44100
FRAMES = RATE * 4


def excerpt(path):
    with wave.open(str(path), 'rb') as source:
        if (source.getframerate(), source.getnchannels(), source.getsampwidth()) != (RATE, 2, 2):
            raise ValueError(f'Unexpected format: {path}')
        samples = array('h', source.readframes(FRAMES))
    if len(samples) != FRAMES * 2 or not any(samples):
        raise ValueError(f'Missing or silent performance: {path}')
    if sys.byteorder != 'little':
        samples.byteswap()
    # Keep original levels. Fade only the cut edges, not the body of a note.
    for n in range(FRAMES):
        gain = min(1, n / 88, (FRAMES - n - 1) / 11025)
        if gain < 1:
            for j in (2*n, 2*n+1):
                samples[j] = round(samples[j] * gain)
    if sys.byteorder != 'little':
        samples.byteswap()
    return samples.tobytes()


def preview(directory, sounds, filename):
    clips = []
    for i, preset in enumerate(sounds):
        name = preset['name']
        path, = directory.glob(f'?? {name}.wav')
        clips.append(excerpt(path))
        print(f'{i*4//60}:{i*4%60:02d} {name}')
    with wave.open(str(directory / filename), 'wb') as output:
        output.setparams((2, 2, RATE, 0, 'NONE', 'not compressed'))
        output.writeframes(b''.join(clips))


if __name__ == '__main__':
    directory = Path(sys.argv[1])
    preview(directory, PRESETS, 'New Sounds.wav')
    preview(directory, ADDITIONS, 'Room and Shimmer.wav')
