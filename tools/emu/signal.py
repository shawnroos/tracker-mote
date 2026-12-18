import math
import wave
from emu.abi import SAMPLE_RATE


def stats(blocks, mono=False):
    peak = 0.0
    energy = 0.0
    n = 0
    finite = True
    for left, right in blocks:
        for v in (left if mono else left + right):
            if not math.isfinite(v):
                finite = False
                continue
            peak = max(peak, abs(v))
            energy += v * v
            n += 1
    return {"peak": peak, "rms": math.sqrt(energy / n) if n else 0.0, "finite": finite}


def read_wav_pcm(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SystemExit("%s: need 16-bit PCM" % path)
        return w.readframes(w.getnframes()), w.getnchannels(), w.getframerate()


def flatten(blocks):
    return [v for left, right in blocks for v in left + right]


def relative_difference(a, b):
    energy = sum(v * v for v in a) or 1.0
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / energy)


def estimate_frequency(samples, lo_hz, hi_hz):
    """Fundamental by autocorrelation peak, like host/test_util.h."""
    best, best_lag = -1.0, 1
    n = len(samples)
    for lag in range(int(SAMPLE_RATE / hi_hz), int(SAMPLE_RATE / lo_hz) + 1):
        acc = sum(samples[i] * samples[i + lag] for i in range(n - lag)) / (n - lag)
        if acc > best:
            best, best_lag = acc, lag
    return SAMPLE_RATE / best_lag


# The scene host/ref_render renders natively as "mod": every modulation
# source routed. Keep the two in step.
def stats_of(samples):
    return math.sqrt(sum(v * v for v in samples) / max(1, len(samples)))


def lcg(seed):
    state = seed
    while True:
        state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
        yield state
