# BOW: physical model performance

The highest peak in the 80-preset screen fell from **543,208 to 516,351 ARM instructions per 128 frames**. That saves 26,857 instructions (4.94%) relative to the [previous optimization](bow-live-report.md) and 10.17% relative to the archived card build. Broken Orbit remained the highest. Every preset used fewer instructions at attack, chord change, release and peak in this screen. All recorded stereo and individual voice samples matched.

These are Unicorn instruction counts. They do not measure Tracker+ CPU use, deadlines or dropouts. The card was not modified.

| Peak work | Archived card | Start of this pass | Final | Reduction this pass |
|---|---:|---:|---:|---:|
| Init, 2 voices | 246,681 | 243,577 | 225,593 | 7.38% |
| Init, 3 voices | 370,005 | 365,349 | 338,373 | 7.38% |
| Broken Orbit, 3 voices, Grip and Wood | 574,816 | 543,208 | 516,351 | 4.94% |
| Same, release through sleep | 528,466 | 496,858 | 469,498 | 5.51% |
| Rack with BOW Init | 791,195 | 788,091 | 769,372 | 2.38% |
| Rack with saved Broken Orbit | 914,062 | 895,294 | 876,206 | 2.13% |

Counts include aligned voice rendering and shared post-processing, not MIDI, control or host work. Including plugin callbacks, the final macro stress peak was 517,147 and the final Broken Orbit rack peak was 893,701.

## Where the savings came from

An instrumented address map of the starting image matched its compiled text bytes and reconciled every instruction in the peak block for both Init and Broken Orbit. Roughly 42,000 instructions mapped to the sympathetic strings and excitation stage, about 20,000 of them floating-point loads or stores. Line counts are approximate because GCC moved instructions between inlined functions. The four-frame radiation kernel accounted for 70,176 instructions.

| Trial | Peak | Outcome |
|---|---:|---|
| 1. Move sympathetic excitation into the existing 32-frame output pass | 532,475 | Inconclusive. Exact screen but saved 10,733 (1.976%), 132 instructions short of qualifying. |
| 2. Stage excitation without overwriting the two sums that radiation supplies | 531,951 | Kept as `a07c20f`. Saved 11,257 (2.07%) vs. 543,208, close to the revised estimate of 11,501. |
| 3. Process eight frames per radiation mode, completing one recurrence before its partner | 516,351 | Kept as `dcc20d3`. Saved 15,600 (2.93%) vs. 531,951, above the 8,000–14,000 estimate. The compiler kept the loop off the stack while halving the number of coefficient-loading passes. |
| 4. Move the synchronous bridge load into a separate function | — | Measurement error: Init stereo differed. Stopped at the first failing check, reverted, no score claimed. |

The retained changes keep the six coupled modes and the cavity in the sample-by-sample feedback path. All four sympathetic strings and 26 output modes advance in sample order with the original stereo addition order. Short groups and incomplete tails advance only the samples present. No change to voice count, control layout, precision or preset format.

## Checks and limits

- Each keep required more than 2% relative improvement over the last retained build twice. No absolute score target. Four matching baseline measurements and three matching final measurements, including fresh builds of both commits, gave zero spread. The measured gain cleared both the spread and the cutoff.
- Three independent voices, velocity 100. MIDI 48/55/64 at block 0, Grip +35 and Wood +40 at block 4, 50/57/65 at block 8 and release at block 16. Each of 80 card-matched patches ran for 20 blocks. Init and Broken Orbit also ran through sleep. The short screen can miss later peaks. Selection and reporting used the same bank; no separate holdout.
- Five matched 517-block scenes included Size movement and two rack runs. The archived B3K and TINES used three slots each, BOW two. This is not a nine-note test. Both builds repeated the five scenes and all three full-tail profiles with cache observation disabled. Per-block work and stereo hashes matched the traced results for each build.
- Both kept builds passed native ASan/UBSan tests, partial-block comparisons, packed assignment and allocation tests, ARM smoke tests, metadata and formatter comparisons, 20 longer macro auditions, bank WAV and patch byte checks, and ZIP integrity.
- Three-voice arena use fell from 138,368 to 138,304 bytes. Measured audio stack watermark fell from 816 to 756 bytes on Init and from 896 to 768 on Broken Orbit. Modeled cache fills across the sampled Broken Orbit rack windows rose from 14,569 to 14,728. That trade-off and the instruction dependencies in the wider kernel make matched physical timing the next useful check. The remaining opportunity in the coupled bank is unknown after trial 4.

## Record

GCC 10.3-2021.10, CE `24e7d401`, Unicorn 2.1.4. Started at `d783789` (same engine as `3617542`, SHA-256 `ac9ccd9a54eb402a9adfc13c5d112683552969cb4448f762d11c75990843f12d`). Final engine `dcc20d3`, 39,972 bytes, SHA-256 `0e0d754aa2bc89a77de626a187cecfd3281bbafea390c0f08e14c14dca479701`.

Four-trial limit reached: two kept, one inconclusive, one error, none not selected, deferred, censored or timed out. Through confirmation: 96 minutes 31 seconds elapsed, including 63 minutes 10 seconds waiting for the shared machine. No paid dispatches or judges ($0); session billing unavailable.

Local evidence: `.context/compound-engineering/ce-optimize/bow-body/experiment-log.yaml`, `build/bow-body/map1.log`, `build/bow-body/pair.log`, `build/bow-body/t3/rack/`. The verified standalone plugin is `build/bow-body/t3/BOW.psyn`. The adjacent ZIP contains only the original 20 presets.
