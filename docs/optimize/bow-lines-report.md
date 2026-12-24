# BOW: string layout and sympathetic vibration

`46091c5` reduces the worst three-voice block from **490,344 to 472,411 packed ARM instructions** versus `056d49f`. That saves 17,933 (3.66%) across two retained changes. Against the archived card image (574,816), the reduction is **17.82%**. These are emulator counts, not Tracker+ CPU or cycle measurements.

## What changed

1. **String layout (`2393dd7`).** Moving frequently used fields ahead of the large buffers in `bow/engine.h` and `bow/string_motion.h` lets ARM loads and stores reach them directly. For example, the old code built two addresses for dispersion state at offsets 1,608 and 1,616. The forecast was 4,000–8,000 fewer instructions on the 80-preset maximum. The measured saving exceeded it: 490,344 → 480,444, down 9,900 (2.02%, minimum 4,904).
2. **Sympathetic vibration (`46091c5`).** The played string gets no sympathetic drive. If both its filter states are exactly zero, it stays at rest for that chunk. `bow/instrument.h` processes the other three strings in order in this case. A newly selected string that is still vibrating takes the original four-string path. No level threshold, shortened tail or change to polyphony. The forecast was 6,000–10,000 fewer instructions against the layout build. The measured saving was in range: 480,444 → 472,411, down 8,033 (1.67%, minimum 4,805).

| Workload | Before | Layout | Final |
|---|---:|---:|---:|
| Init, two voices | 218,575 | 214,283 | 208,118 |
| Init, three voices | 327,846 | 321,408 | 310,334 |
| Init, three including dispatch | 334,391 | 328,780 | 314,032 |
| Broken Orbit, Grip/Wood move | 490,344 | 480,444 | 472,411 |
| Broken Orbit, release | 442,723 | 434,749 | 430,049 |
| Saved Broken Orbit, three voices | 478,057 | 468,163 | 463,303 |
| Size move | 329,793 | 323,733 | 310,330 |
| Rack, Init | 762,535 | 758,901 | 753,027 |
| Rack, saved Broken Orbit | 860,031 | 854,059 | 853,172 |
| Three-voice arena, bytes | 137,280 | 136,448 | 136,928 |
| Stress stack watermark, bytes | 644 | 628 | 728 |

The matched rack used the archived B3K/TINES/BOW engines with 3/3/2 voices, changing only BOW. Rack peak including callbacks fell from 877,999 to 871,957 to 869,209. **The final change saved only 0.10% on the rack render peak**, and sampled modeled cache fills rose from 13,641 to 13,895 to 14,365. The solo stack watermark also increased. Compare live playback with the same rack before relying on extra headroom. No installation or card changes.

## Verification

Six original measurements and three final measurements had zero spread. Each change cleared the 1% incremental threshold twice. Clean builds from the baseline archive and the final source (archive plus the exact committed patch) reproduced the packed images and complete measurement directories byte for byte. With cache tracing off, both builds reproduced all three full tails and five matched scenes.

All 80 short screens matched stereo and individual voice samples. Every peak, attack, change and release improved. Init and Broken Orbit also ran to sleep. The worst Broken Orbit block shifted from 6 to 13. No independent holdout: the same bank guided selection and reporting. The short screens need not capture later modulation peaks.

A separate packed test started on each of the four strings, then switched three times while playing. It checked that the newly selected string actually held vibration. Both lanes matched the layout build through sleep in all four runs (67 blocks each). A negative control erased the residual vibration at the first switch in a separate emulator run. Both lanes changed, showing the test could catch a lost tail.

Assignment, constrained allocation and refusal, metadata, patch bytes, cold and reused histories, low-note wrapping, partial blocks, native tests, packed ARM smoke including four voices, bank WAV and ZIP checks passed. The ZIP includes the original 20 patches only.

## Rejected trials and diagnosis

Two consecutive misses stopped each of the first two passes. All four changes were reverted. The user approved each continuation.

- **Trial 2:** Updating delay counters at block exit raised the worst peak by 54, Init by 1,604 and 78 preset peaks. Audio matched.
- **Trial 3:** Mirroring the wrap sample and selecting plain reads at block setup passed 1,031,808 direct sanitized interpolation checks, including 129,304 across wrap. The packed plugin nevertheless changed Init audio. No score. The cause is unresolved.
- **Trial 4:** Specializing the resting string changed which product rounded first in the sympathetic sum. That sum differed by sample 4 on every Init voice. On the third voice, the first left-channel difference was at sample 237.
- **Trial 5:** Explicit fused accumulation restored the sum for all 384 samples monitored on each of the three voices. But I misread the filter order. The verified binary computes `(input - old rolloff) - new bass`, not `(input - new bass) - old rolloff` as forced in this trial. The filter input differed at samples 2, 4 and 3, and left output at 4, 10 and 4 respectively (zero-based).

Read-only register traces reproduced the subtraction order on all 1,152 monitored samples per binary. Trial 6 kept the ordered sum and left the filter expression alone. Only the unmodified packed measurements qualified it.

## Stopping point and evidence

The last trial succeeded. Less than seven minutes remained for a further trial that took over 14 minutes to build and verify, excluding waits. This is a time limit, not a plateau. The layout build's profile predates the new sympathetic path. Re-profile the new peak at block 13 before estimating further savings.

Through the last confirmation: 112m 41s elapsed, including 59m of load and slot waits. Kept: 2. Failed regression gate: 1. Measurement errors: 3. Not selected: 0. Inconclusive, censored, deferred and timed out: 0 each. No paid tools, agents or judges ($0); session billing unavailable.

Local ledger: `.context/compound-engineering/ce-optimize/bow-lines/experiment-log.yaml`. Evidence: `build/bow-lines/` (`trial1.log` through `trial6.log`, `map1.log`, `wrap.cpp`, `pair/`, `excitation-probe.py`, `restored-after5.log`, `switch.py`, `pair6/`). Verified plugin: `build/bow-lines/t6/BOW.psyn`, 38,592 bytes, SHA-256 `f898dac18d99ef2c41780299dbc18fbd857659be76edb417d06055f806ab4a64`.
