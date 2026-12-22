"""Render the compiled B3K.psyn in Unicorn. No effects, edits or normalization."""
from array import array
import math
from pathlib import Path
import sys
import wave

from device import Device, Part
from emu.abi import SAMPLE_RATE, BLOCK_SIZE


def riff(hold):
    # Two clipped stabs, a connected blues figure, then a held voicing.
    for gap in (105, 240):
        hold(140, 53, 60, 63, 69)
        hold(gap)
    for length, notes in [(240, (72,)), (85, (72,75)), (70, (75,)),
                          (65, (75,76)), (140, (76,)), (80, (76,77)),
                          (250, (77,)), (90, (75,77)), (100, (75,)),
                          (70, (72,75)), (240, (72,))]:
        hold(length, *notes)
    hold(150)
    hold(340, 58, 62, 65, 72)
    hold(90)
    hold(1000, 53, 57, 63, 67)

def render(image, out):
    device = Device(image)
    part = Part(device)
    part.dry()
    frames = array('h')
    section = 0
    peak = energy = 0.
    start = 0
    seconds = 0.

    def hold(ms, *notes, velocity=100):
        nonlocal seconds, peak, energy
        part.play(notes, velocity)
        seconds += ms / 1000
        target = round(seconds * SAMPLE_RATE / BLOCK_SIZE) * BLOCK_SIZE
        while len(frames) < target:
            for x in part.render():
                peak = max(peak, abs(x))
                energy += x*x
                frames.append(round(x * 32767))

    def registration(bars, harmonic, soft=1, fast=1):
        part.bars(bars)
        part.set(11, harmonic)
        part.set(12, soft)
        part.set(13, fast)

    def finish(name):
        nonlocal start, peak, energy, section
        hold(250)
        section += 1
        rms = math.sqrt(energy / (len(frames) - start))
        if not .001 < rms < .5 or not 0 < peak < 1:
            raise ValueError((name, peak, rms))
        print(f'{start/SAMPLE_RATE:5.2f}s  {name:16s} peak {20*math.log10(peak):5.1f} '
              f'RMS {20*math.log10(rms):5.1f} dBFS', flush=True)
        start, peak, energy = len(frames), 0., 0.

    registration('008000000', 0)
    riff(hold)
    finish('Bare eight')

    registration('888000000', 2)
    riff(hold)
    finish('Jazz / third')

    registration('000000008', 1, soft=0, fast=0)
    # Only percussion is audible: the 1-foot contact is borrowed. Add
    # notes under a held key, then release everything and restrike.
    hold(400, 60)
    hold(360, 60, 64)
    hold(420, 60, 64, 67)
    hold(150)
    hold(700, 60, 64, 67)
    finish('Second / decay')

    registration('888000000', 0)
    chord = (46, 56, 60, 65)
    for bars in ('888000000', '888400000', '888800000', '888840004',
                 '888860008', '888888888'):
        part.bars(bars)
        hold(390, *chord)
    hold(120)
    hold(220, 48, 55, 58, 64)
    hold(120)
    hold(180, 49, 56, 59, 65)
    hold(100)
    hold(720, 48, 55, 58, 64)
    finish('Held drawbars')

    registration('808000008', 0)
    for note in (84, 86, 87, 89, 90, 91, 93, 94, 96):
        hold(115, note)
        hold(28)
    hold(750, 72, 79, 84, 96)
    finish('Foldback')

    part.close()
    if device.violations or device.forbidden_calls or section != 5:
        raise RuntimeError((device.violations, device.forbidden_calls))
    if sys.byteorder == 'big':
        frames.byteswap()
    with wave.open(str(out / 'B3K-dry.wav'), 'wb') as wav:
        wav.setparams((1, 2, int(SAMPLE_RATE), 0, 'NONE', ''))
        wav.writeframes(frames.tobytes())


if __name__ == '__main__':
    render(*map(Path, sys.argv[1:]))
