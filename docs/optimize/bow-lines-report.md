# BOW: string state layout

`2393dd7` reduces the worst three-voice block from **490,344 to 480,444 packed ARM instructions** versus `056d49f`. That saves 9,900 (2.02%), above the 1% minimum of 4,904. Against the archived card image (574,816), the reduction is 16.42%. These are emulator counts, not Tracker+ CPU or cycle measurements.

## What changed

The string loop used extra instructions to reach frequently used fields behind large buffers. Moving the scalar fields ahead of the delay lines and output scratch lets ARM loads and stores use shorter offsets. For example, the old code built two addresses for dispersion state at offsets 1,608 and 1,616; the new code accesses that state directly. The only retained edits reorder private members in `bow/engine.h` and `bow/string_motion.h`. No sample calculations, delay lengths, voices or modes changed.

The standalone forecast was 4,000–8,000 fewer instructions on the 80-preset maximum. The measured saving exceeded that range. This was the only retained change, so the clean integrated result is also 9,900.

| Workload | Before | After |
|---|---:|---:|
| Init, two voices | 218,575 | 214,283 |
| Init, three voices | 327,846 | 321,408 |
| Init, three including dispatch | 334,391 | 328,780 |
| Broken Orbit, Grip/Wood move | 490,344 | 480,444 |
| Broken Orbit, release | 442,723 | 434,749 |
| Saved Broken Orbit, three voices | 478,057 | 468,163 |
| Size move | 329,793 | 323,733 |
| Rack, Init | 762,535 | 758,901 |
| Rack, saved Broken Orbit | 860,031 | 854,059 |
| Three-voice arena, bytes | 137,280 | 136,448 |
| Stress stack watermark, bytes | 644 | 628 |

The matched rack used the archived B3K/TINES/BOW engines with 3/3/2 voices, changing only BOW. Rack peak including callbacks fell from 877,999 to 871,957. **Sampled modeled cache fills rose from 13,641 to 13,895** on that scene, despite falling on BOW alone. Compare the two builds in live playback before relying on extra headroom. No installation or card changes.

## Checks and stopping point

Five baseline measurements and four final measurements had zero spread. Clean archives reproduced both packed images and their complete measurement directories byte for byte. The measured gain cleared both the spread and the relative threshold. With cache tracing off, each build reproduced all three full tails and five matched scenes.

All 80 short screens matched stereo and individual voice samples. Every peak, attack, change and release improved. Init and Broken Orbit also ran to sleep. No independent holdout: the same bank guided selection and reporting. The short screens need not capture later modulation peaks.

Assignment, constrained allocation and refusal, metadata, patch bytes, cold and reused histories, low-note wrapping, partial blocks, native tests, packed ARM smoke including four voices, bank WAV and ZIP checks passed. The ZIP includes the original 20 patches only.

Two consecutive misses ended the round. Both were reverted:

1. Updating delay counters at block exit raised the worst peak by 54, Init by 1,604 and 78 preset peaks. Audio matched.
2. Mirroring the wrap sample and selecting plain reads at block setup passed 1,031,808 direct sanitized interpolation checks, including 129,304 across wrap. The packed plugin nevertheless changed Init audio. No score. The cause is unresolved; a direct delay test alone cannot qualify a build.

The retained build's instruction map attributes about 22,659 instructions to string delay reads and 59,079 to `Mode::process`. Attribution is approximate, not a savings estimate. Further gains are unknown. Hardware timing of the rack is more informative than another delay rewrite at this point.

## Continuation: sympathetic strings

The played string receives no sympathetic drive. If its two filter states are exactly zero, it stays at rest until the next selection. Both trials tried processing just the other three strings in that case, preserving the full four-string path when a newly selected string still rings. Both changed packed Init audio before scoring. Both were reverted, reaching the two-miss stop again.

- **Trial 4:** The compiler rounded the second driven product first instead of the first. The sympathetic sum differed by sample 4 on every Init voice. On the third voice, the first left-channel difference was at sample 237.
- **Trial 5:** Explicit fused accumulation restored the sympathetic sum for all 384 samples monitored on each of the three voices. But I misread the original filter order. The verified binary computes `(input - old rolloff) - new bass`, not `(input - new bass) - old rolloff` as forced in this trial. The filter input differed at samples 2, 4 and 3, and left output at 4, 10 and 4 respectively (zero-based).

Read-only register traces reproduced the emitted subtraction order on all 1,152 monitored samples per binary. They do not qualify a change. If revisiting this path, isolate the sum correction and explicitly test a string change with residual vibration. A clean rebuild after rollback matched the verified image and full bank and tail results byte for byte.

## Evidence

Through the last confirmation: 77m 55s elapsed, including 43m of load and slot waits. Kept: 1. Failed regression gate: 1. Measurement errors: 3. Not selected: 0. Inconclusive, censored, deferred and timed out: 0 each. No paid tools, agents or judges ($0); session billing unavailable.

Local ledger: `.context/compound-engineering/ce-optimize/bow-lines/experiment-log.yaml`. Evidence: `build/bow-lines/` (`trial1.log` through `trial5.log`, `map1.log`, `wrap.cpp`, `pair.log`, `pair/`, `excitation-probe.py`, `restored-after5.log`). Verified plugin: `build/bow-lines/t1/BOW.psyn`, 38,120 bytes, SHA-256 `f038db939efa6443e4263985965178befe880e58fa82d692f07d3529a8098764`.
