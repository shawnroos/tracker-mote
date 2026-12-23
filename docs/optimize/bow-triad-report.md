# BOW: four-sample radiation trials

Peak three-voice render work fell from **411,357 to 370,005** emulated Thumb instructions per 128 frames (41,352 fewer, 10.05%). Reference: `8675e8d`. Final: `11aeed1`. The measured gain cleared the 2% threshold. These are instruction counts, not hardware cycles.

| Build (packed SHA-256 prefix) | Three voices | Two voices | Stereo vs. reference |
| --- | ---: | ---: | --- |
| Reference `e8615f0137e8` | 411,357 | 274,249 | Identical on repeat |
| Four samples per pair `6fb7ca2804ab` | 391,653 | 261,113 | Different in both mixes |
| Ordered arithmetic `6c8b8f0b73cf` | 540,540 | 360,371 | Identical in both mixes |
| Inline recurrence `9b0793f543f9` | 395,967 | 263,989 | Identical in both mixes |
| Final, 32-frame output pass `342c1039e5fc` | 370,005 | 246,681 | Identical in both mixes |

The original output loop executes 25 instructions per mode pair × 13 pairs × 128 frames × 3 voices = 124,800 instructions (30.3% of peak). All 26 output modes and six coupled modes still run at audio rate. Only the output modes run in groups, so string feedback never waits for a group to finish.

1. Grouping four frames cut peak work by 4.79%, below the estimated 10%. GCC changed the arithmetic order when it unrolled the recurrence. The three-voice mix differed by at most 0.00000212 in float amplitude. The first two-voice mismatch was byte 17. This is not a listening test.
2. Explicit fused multiply-adds and ordered sums restored the reference PCM but raised work by 31.40% instead of the estimated 4–10% reduction. GCC emitted calls to `Radiation::process` at offsets `0x2494` and `0x24b0` inside the loop, or 9,984 calls per three-voice block.
3. Inlining the ordered recurrence (`4d28228`) removed those calls. Peak work dropped 3.74% vs. reference (estimate: about 5%). This build also shrank the bridge history from 2,048 to 1,024 floats per voice. At the minimum pitch the bridge needs at most half a period, about 954 samples plus interpolation. The other delay lines are unchanged.
4. Processing the output in 32-frame chunks (`11aeed1`) reduced work a further 6.56% vs. step 3 (estimate: 3–7%). Each voice stores its own scratch data. The engine flushes partial groups at block boundaries and when a tail ends.

## Tradeoffs and checks

| Metric | Reference | Final |
| --- | ---: | ---: |
| Three-voice peak including MIDI | 418,862 | 376,961 |
| Three-voice peak arena bytes | 146,016 | 138,400 |
| Audio stack watermark, bytes | 420 | 856 |
| Packed bytes | 37,724 | 40,084 |

`bow/triad.py` measured Init for 192 blocks at 44.1 kHz with attack, held notes, retrigger and release. Render counts exclude MIDI and host work. Both reference runs agreed, with zero spread. Both kept builds also ran twice with identical results. The two rejected builds ran once each. No separate performance holdout was configured.

For each kept build, the 192-block stereo mixes matched byte for byte. All 20 serialized patches and their 80-block stereo renders with a macro change and release matched, as did the full bank WAV. Native sanitizer tests, variable-length blocks, low pitch and wraparound comparisons, packed ARM smoke tests, selection at 72/80/96/120 KiB, clean allocation refusal, and ZIP integrity passed. Hardware stack headroom, model selection and concurrent B3K/TINES playback remain unverified.

## Run record

The first round paused after two rejections. The continuation kept two changes, reaching the four-trial cap. Elapsed time: about 108 + 28 minutes, mostly waiting for the shared slot, with one queue timeout. No paid tools, workers or judges; session billing unavailable. Local evidence: `build/bow-speed/experiment-log.yaml`. The final plugin, ZIP and benchmark arrays are under `build/bow-speed/stage32/`.

Cavity delay caching and disconnected modulation remain unmeasured. Skipping completed attack work alone has limited potential: the first block already takes 366,527 instructions, leaving less than 1% off the final peak if that block stays unchanged.
