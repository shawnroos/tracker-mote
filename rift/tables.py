"""Compile original periodic transfer tables. No external samples or runtime FFT."""
from math import exp, sin, sqrt, tau
from pathlib import Path
import sys

NAMES = ('Fang', 'Throat', 'Rotor', 'Chrome', 'Fray', 'Hollow', 'Pulse', 'Shards', 'Acid', 'Shapes',
         'User', 'Hammer', 'Bow', 'Air')
# User is a saved selector, never a row in the immutable sample bank.
USER = NAMES.index('User')
FACTORIES = NAMES[:USER] + NAMES[USER+1:]
LEVELS = [(256, 48), (128, 24), (64, 12), (32, 6), (32, 3), (32, 1)]
FRAMES = 9


def partial(name, h, x):
    # Keep the fundamental aligned. Move *bands* of partials, not just brightness.
    def peak(center, width):
        return exp(-.5 * ((h - center) / width) ** 2)
    if h == 1:
        return 1., 0.
    if name == 'Fang':
        return (1.6 * peak(2 + 20*x*x, .7 + x) + .5 * peak(6 + 34*x, 2)) / sqrt(h), 0.
    if name == 'Throat':
        return .8 * peak(2 + 6*x, .9) + .48 * peak(17 - 7*x, 1.4), .12*h
    if name == 'Rotor':
        return (.6 + .4*sin(h*x*4)) / sqrt(h), .27*h + x*(h % 4)*1.1
    if name == 'Chrome':
        return .9 * (peak(3 + 8*x, .7) + peak(7 + 24*x, 1)) / h**.3, h*1.4
    if name == 'Fray':
        return (x + .1) * (.25 + .75*abs(sin(31*h))) / h**.38, sin(7*h)*x*5
    if name == 'Hollow':
        return (1 - x if h % 2 else x) * 1.6 / h, .25*h
    if name == 'Pulse':
        return sin(h*(.05 + .45*x)*tau/2) / (h*sin((.05 + .45*x)*tau/2)), h*1.57
    if name == 'Shards':
        return (peak(4 + 36*x, 2) + .8*peak(31 - 27*x, 1.2)) * (h % 3 != 0) * .44, h*2.1
    if name == 'Acid':
        return (1 + 4*peak(3 + 12*x, 1.3)) / h, 0.
    if name == 'Shapes':
        return (2*x if x <= .5 else (1 if h % 2 else 2 - 2*x)) / h, 0.
    # Low scan: physical cues. The last six frames trade the low partials
    # for moving groups of upper harmonics. Keep energy below the upper
    # pitch mip cutoffs too, so a high flute can break up like a low note.
    t = min(1., max(0., (x - .20) / .80))
    t = t*t*(3 - 2*t)
    if name == 'Hammer':
        # A felt hammer strikes away from the bridge, suppressing every
        # eighth partial. Open the dampers onto two competing sets of tines.
        felt = (abs(sin(tau*h/16)) / .383) * exp(-h/(3.6+14*x)) / h**1.24
        tines = .93*peak(4+13*t, .68) + .74*peak(13-7*t, .79) + .64*peak(15+25*t, 1.1)
        return (1-t)*felt + t*tines, .16*h + 2.4*t*sin(3.7*h)
    if name == 'Bow':
        # Saw-like string with a low body resonance; as pressure builds,
        # teeth spaced five harmonics apart cut across a moving bridge peak.
        wood = (1 + .72*peak(4, 1.1) + .6*peak(10, 2)) / h**(1.14-.46*x)
        teeth = .78*peak(6+15*t, 1.4) + (.77 if h%5==2 else .075)*peak(7+9*t, 14)
        return (1-t)*wood + t*teeth, .12*sin(h) + 2.8*t*sin(h*h*.31)
    if name == 'Air':
        # Start near a sine with a second register. Narrow, widely separated
        # whistles overtake the bore, with an odd-harmonic jet above them.
        bore = (.108+1.17*x)*peak(2, .39) + (.04+.66*x)*peak(3, .57)
        jet = 1.1*peak(3+6*t, .56) + .79*peak(6+11*t, .72)
        jet += (.63 if h%2 else .05)*peak(10+19*t, 3.8)
        return (1-t)*bore + t*jet, .39*h + t*1.71*(h%4)
    raise ValueError(name)


def frame(name, pos):
    coefficients = [partial(name, h, pos) for h in range(1, 49)]
    cycles = []
    for size, limit in LEVELS:
        cycles.append([sum(a*sin(tau*h*j/size + phase)
                           for h, (a, phase) in enumerate(coefficients[:limit], 1))
                       for j in range(size)])
    # Same gain across pitch levels: dropping harmonics must not pump the fundamental.
    gain = 31500 / max(abs(v) for cycle in cycles for v in cycle)
    return [round(v*gain) for cycle in cycles for v in cycle]


def generate():
    stride = sum(size for size, _ in LEVELS)
    yield f'constexpr int frames = {FRAMES}, stride = {stride}, factories = {len(FACTORIES)}, userTableId = {USER};'
    yield 'constexpr const char* tableNames[] = {' + ', '.join(f'"{n}"' for n in NAMES) + '};'
    yield 'constexpr Level levels[] = {'
    offset = 0
    for size, limit in LEVELS:
        yield f'    {{{offset}, {size}, {limit}}},'
        offset += size
    yield '};'
    yield 'alignas(32) constexpr int16_t bank[factories][frames * stride] = {'
    for name in FACTORIES:
        yield '{'
        for j in range(FRAMES):
            values = frame(name, j/(FRAMES-1))
            yield ','.join(map(str, values)) + ','
        yield '},'
    yield '};'


if __name__ == '__main__':
    Path(sys.argv[1]).write_text('\n'.join(generate()) + '\n')
