"""Render only the contents of the preview archive. No external effects."""
from array import array
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import wave
from zipfile import ZipFile

from audition import riff
from device import Device, Part
from emu.abi import BLOCK_SIZE, SAMPLE_RATE
from patch_codec import decode_patch
from presets import ENGINE, PATCHES


class Take:
    def __init__(self, part):
        self.part = part
        self.audio = array('h')
        self.ms = 0

    def hold(self, ms, *notes):
        self.part.play(notes)
        self.ms += ms
        blocks = round(self.ms * SAMPLE_RATE / (1000 * BLOCK_SIZE))
        while len(self.audio) < 2 * blocks * BLOCK_SIZE:
            left, right = self.part.stereo()
            for l, r in zip(left, right):
                self.audio.extend((round(l * 32767), round(r * 32767)))

    def finish(self, label):
        self.hold(250)
        rms = math.sqrt(sum(x*x for x in self.audio) / len(self.audio))
        peak = max(map(abs, self.audio))
        if not 30 < rms < 16000 or peak >= 32767:
            raise ValueError((label, peak, rms))
        print(f'{label}: {self.ms} ms, RMS {20*math.log10(rms/32767):.1f} dBFS, '
              f'peak {20*math.log10(peak/32767):.1f} dBFS', flush=True)
        return self.audio, rms


def save(path, frames):
    if sys.byteorder == 'big':
        frames = frames[:]
        frames.byteswap()
    with wave.open(str(path), 'wb') as wav:
        wav.setparams((2, 2, int(SAMPLE_RATE), 0, 'NONE', ''))
        wav.writeframes(frames.tobytes())


def render(archive, out):
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        m = Device(z.extract(ENGINE, tmp))
        p = Part(m)

        def start(name):
            patch, tail = decode_patch(z.read(PATCHES + name + '.patch'))
            if tail:
                raise ValueError(name)
            p.load(patch)
            return Take(p)

        clips = []
        for stage in ('Direct','C3','Leslie'):
            take = start('Jazz Trio')
            if stage != 'Leslie':
                p.dry()
                if stage == 'C3':
                    p.set(16,6)
            riff(take.hold)
            audio, rms = take.finish(stage)
            save(out / f'B3K-{stage}.wav', audio)
            clips.append((audio, rms))
        target = min(rms for _, rms in clips)
        comparison = array('h')
        for audio, rms in clips:
            comparison.extend(round(x*target/rms) for x in audio)
            comparison.extend([0] * (8*int(SAMPLE_RATE) - len(audio)))
        save(out / 'B3K-Stages.wav', comparison)

        take = start('Gospel Swell')
        chord = (46, 56, 60, 65)
        take.hold(1200, *chord)
        p.macro(0, 1)
        for i in range(12):
            p.macro(1, i/22)
            p.macro(3, i/15)
            take.hold(260, *chord)
        take.hold(480, 48, 57, 60, 65)
        take.hold(150)
        take.hold(580, 49, 58, 61, 65)
        take.hold(110)
        take.hold(1860, 48, 58, 62, 67)
        p.macro(0, 0)
        take.hold(2550, 48, 58, 62, 67)
        take.hold(220)
        take.hold(2400, 41, 57, 60, 67)
        audio, _ = take.finish('Slow / fast / slow')
        save(out / 'B3K-Swell.wav', audio)

        reel = array('h')
        for sound in ('Brushwork','Glass Answer','Rock Chord','Sunday Air'):
            take = start(sound)
            if sound == 'Rock Chord':
                for note in (72,79,84,87,89,90,91,94,96):
                    take.hold(125, note)
                    take.hold(25)
                take.hold(500, 51,58,63,67)
                take.hold(125)
                take.hold(1550, 53,60,65,69)
            else:
                riff(take.hold)
            audio, _ = take.finish(sound)
            reel.extend(audio)
            reel.extend([0] * (8*int(SAMPLE_RATE) - len(audio)))
        save(out / 'B3K-Bank.wav', reel)
        p.close()
        if m.violations or m.forbidden_calls:
            raise RuntimeError((m.violations,m.forbidden_calls))


if __name__ == '__main__':
    render(*map(Path, sys.argv[1:]))
