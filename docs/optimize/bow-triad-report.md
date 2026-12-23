# BOW: four-sample radiation trials

The build from `8675e8d` remains the reference and the result. Peak three-voice render work stayed at **411,357 → 411,357** emulated Thumb instructions per 128 frames (0 saved, 0%). Neither trial met both requirements: a reduction beyond 2% and identical stereo samples. Both changes were removed.

| Standalone build (packed SHA-256 prefix) | Three voices | Two voices | Stereo vs. reference |
| --- | ---: | ---: | --- |
| Reference and final `e8615f0137e8` | 411,357 | 274,249 | Identical on repeat |
| Four samples per pair `6fb7ca2804ab` | 391,653 | 261,113 | Different in both mixes |
| Ordered arithmetic `6c8b8f0b73cf` | 540,540 | 360,371 | Identical in both mixes |

The original output loop executes 25 instructions per mode pair × 13 pairs × 128 frames × 3 voices = 124,800 instructions (30.3% of peak). The six coupled modes still feed the string at audio rate in both trials. Neither trial removed resonances.

1. Grouping four frames cut peak work by 4.79%, below the estimated 10%. GCC changed the arithmetic order when it unrolled the recurrence. The three-voice mix differed by at most 0.00000212 in float amplitude. The first two-voice mismatch was byte 17. This is not a listening test.
2. Explicit fused multiply-adds and ordered sums restored the reference PCM but raised work by 31.40% instead of the estimated 4–10% reduction. GCC emitted calls to `Radiation::process` at offsets `0x2494` and `0x24b0` inside the loop, or 9,984 calls per three-voice block. A follow-up could keep the same arithmetic and inline the recurrence. Its benefit is unknown.

## Checks and limits

`bow/triad.py` measured Init for 192 blocks at 44.1 kHz with attack, held notes, retrigger and release. Counts exclude MIDI and host work. The two reference runs had zero spread, identical block arrays and identical PCM. The final plugin has the same SHA-256 as that reference; confirmation uses the repeat, not a third run. Each trial ran once. Neither passed screening, so neither proceeded to the full patch bank or short-block tests. No holdout, realtime cycle measurements, hardware selection or concurrent B3K/TINES test.

Stopped after two consecutive rejected trials (one PCM failure, one regression; zero kept). Three other ideas were not tested: cavity delay caching, completed attacks and disconnected modulation. About 108 minutes elapsed, mostly waiting for the shared slot, including one queue timeout before execution. No paid tools or subagents; session billing unavailable. Local evidence: `build/bow-speed/experiment-log.yaml`, with each candidate's diff, image and measurements in the sibling `group4/` and `exact4/` directories.
