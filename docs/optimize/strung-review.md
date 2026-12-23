# STRUNG: review fixes and packed ARM profile

The original plugin could fault during selection before playing a note. Metadata and labels now require **no plugin heap**. After the [three DSP changes](#cpu-results), the busiest four-voice block takes **4.66% fewer emulated instructions** than the corrected build at `68d4c0d`. The final build uses **85,184 fewer arena bytes** than the original at `41a9cdf`.

This is an emulator result, not a Tracker+ timing or pattern-load qualification. No firmware or card change is needed to reproduce it.

## Findings and fixes

| Severity | Failure in the original | Correction and evidence |
|---|---|---|
| P0 | Selecting STRUNG built temporary SDK metadata, layouts and formatter closures. On a fresh instance this made 120 allocator calls and briefly needed 18,592 bytes beyond the image. With 16 KiB free, selection wrote to unmapped address `0x18`. It also faulted at 12, 8, 4, 2 and 0 KiB. | `editor.h` writes the schema and both exported layouts directly to CE. The fixed-size formatter writes to CE's buffer. Metadata with null and live patch pointers, followed by all 125 default labels, works even with zero bytes free. Creating a voice still requires memory and can return null. CE may then have a silent lane. |
| P1 | The SDK's monophonic key stack treated a stolen pluck as a note to play again. After 48 → 67 → release 67, 48 sounded again. A spent, asleep voice still claimed its old note. A zero-velocity note-on took ownership instead of lifting. | `plugin.cpp` retains only the last pitch and velocity for CE. A pending strike or the actual engine gate determines ownership. Stale lifts cannot release the replacement pitch. An ordinary lift leaves the release tail intact. |
| P1 | In Follow Env 1, switching a sustaining ADSR or AR to one-shot AD could leave the envelope in sustain. AD ignores a normal lift, so the string could run until the safety cutoff. | `performance.h` maps sustain to the equivalent point on the AD decay, and skips a decay that no longer exists on entering AR. Both 20 ms decay reproductions sleep within 12 blocks of lifting. |
| P2 | A Trigger repeat kept the original string model after the selector changed, even though the shared body had already changed. | `engine.h` samples the model on each actual excitation. The direct buses match before the repeat and diverge after it, without counting changes to the shared body. |
| P2 | Non-finite control or tempo values could alter the render or reach an indexed lookup. The SDK uses fast-math, so a normal floating-point finiteness test is not reliable here. | Reject non-finite control values before clamping or indexing, and use 120 BPM for invalid tempo. A packed invalid-input comparison matches the clean control. |
| P2 | Each lane carried a complete stereo room and soundboard, though CE only invokes post-process on lane zero. | Only the lead lane owns a `StringBed`. It is constructed in the same checked allocation as that lane. Two independent parts, cancelled chord members, destruction, replacement, and allocation failure are covered in `lifecycle.py`. |
| P2 | A routed Trigger can keep the waveguide clocking indefinitely without firing again. The signed write head could overflow after roughly 13.5 hours at 44.1 kHz. | `waveguide.h` removes a whole ring at a block boundary once two rings have elapsed. The write index and at least one full history remain valid. The bank comparison crosses this boundary; no 13-hour device soak is claimed. |
| P2 | The old smoke test counted two voice blocks and two later post-process blocks. Its sum was not a simultaneous peak, and its audio thresholds could miss numerical drift. | `measure.py` checks the decoded files and hashes the actual stereo results. Its optional profile pairs the voice and post costs of the **same** block. |

### Compatibility

The original image failed the new lifecycle probes (seven assertion failures including both envelope shapes, plus the low-memory fault). The fixed image passes all nine tests, the native ASan/UBSan suite, the existing packed smoke checks and the patch decoder. There were no audio-time allocations or forbidden calls in the measured runs. Metadata, macro assignments, editor labels, half-precision bounds and all 16 serialized patch payloads match. The ZIP itself changes because its guide embeds the engine digest.

A second comparison replayed the existing four-second `bank_audio.take` performance on both packed builds for every preset at neutral, halfway and maximum M6. **All 48 stereo float32 streams matched byte for byte**, including the shared room, a single pluck and a two-note response. Both builds reached voice sleep. The 6,144-block check is part of `make check`; the longer A/B was run separately.

The first adapter rewrite passed the musical smoke tests but changed the stereo hashes. The original GCC build evaluated some SDK polynomials separately and fused others with the caller's gain. Changing the surrounding translation unit altered those decisions. The first observed mismatch was a wood-mode cosine, 0.997368276 vs 0.997368395. Moving the model lookup inside excitation also changed the order of the skin impulse multiplications. Preserving the specific float32 boundaries and selecting the model just before excitation restored the original hashes. **Do not refresh the reference to accept a compiler change.**

## Packed measurements before CPU optimization

Both images use the CE SDK at `24e7d401` and GNU Arm Embedded 10.3-2021.10. The baseline is STRUNG at `41a9cdf`, rebuilt byte-for-byte against the existing image and bank. The arena comparison uses the same metadata and voice lifecycle in both runs, including the image and allocator headers, not the total device heap.

| Quantity | Original | Corrected |
|---|---:|---:|
| Packed image, bytes | 70,668 | 44,340 |
| Image in arena, including header | 68,576 | 43,168 |
| Metadata retained, bytes | 2,048 | 0 |
| Lane zero, bytes | 53,280 | 50,624 |
| Each other lane, bytes | 53,280 | 34,400 |
| Four-lane arena peak, bytes | 283,744 | 196,992 |
| Stack watermark during bank replay, bytes | 400 | 392 |
| Mean instructions per block | 288,008 | 288,152 |
| 95th percentile | 317,642 | 317,793 |
| Largest aligned block | 333,854 | 333,993 |

The workload is 16 decoded patches × two performances × 192 stereo blocks of 128 frames at 44.1 kHz. Each starts at 120 BPM with MIDI 62, 50, 69, 57 in lane order, velocity 100. The held performance lifts at block 128. The edited performance applies M6 at block 32, Yuri and pitch bend at 64, replaces the chord two semitones higher at velocity 113 at 96, and lifts at 160. The harness rounds each bus addition to float32 and runs the shared post-process once. Costs include voice DSP and shared processing, not MIDI delivery, parameter notifications, activity checks, host mixing, effects or interrupts.

### What costs the most

**Bird Relay, edited, block 160** is the worst measured block. Its four strings cost 271,413 instructions and the shared stereo output costs 62,580. The release is busier than the initial attack. The dry Koto and Shamisen peaks are within 0.2% of one another in the held run for different reasons: the Shamisen runs two additional local modes, while the Koto carries seven additional open strings in its shared bed.

| Packed peak by active lanes | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|
| Koto, held | 103,527 | 164,515 | 225,503 | 286,519 |
| Shamisen, held | 94,193 | 158,135 | 222,125 | 286,095 |
| Bird Relay, edited | 132,184 | 201,788 | 267,279 | 333,993 |

Smaller runs play the corresponding prefix of the chord. Humanize recomputes the roll, so these are independent peaks, not a fixed cost per added lane. The four-lane profile reproduced each selected 192-block trace and stereo digest. Source groups below use an ELF whose code and constant data matched the measured release byte-for-byte. Inlining and register scheduling make the groups approximate, not a prediction of savings.

| Bird Relay, block 160 | Instructions | Share |
|---|---:|---:|
| Waveguide, interpolation and finger taps | 66,115 | 19.8% |
| Local bridge | 39,936 | 12.0% |
| Pick, returning hand and wood response | 37,920 | 11.4% |
| Polarizations | 33,304 | 10.0% |
| Gain and output | 30,012 | 9.0% |
| Radiation | 24,632 | 7.4% |
| Sawari | 23,552 | 7.1% |
| Open strings | 21,899 | 6.6% |
| Room | 20,047 | 6.0% |
| Shared shell | 14,976 | 4.5% |
| Modulation matrix and clocks | 2,561 | 0.8% |

The table omits setup, mixing, limiting and unattributed instructions. The matrix is a poor first target: even removing all of its measured work would save less than one percent at this peak.

### Which existing knobs change cost?

One setting at a time, on the same packed plugin. These control changes **alter the sound**. They show where work is spent, not how much a transparent optimization would save.

| Change from the preset | Koto peak | Shamisen peak | Bird Relay edited peak |
|---|---:|---:|---:|
| Reference | 286,519 | 286,095 | 333,993 |
| Room: 0 → 53% on the dry pair, 53% → 0 on Bird Relay | 306,294 | 305,822 | 313,956 |
| Damping: 0 → 37% on the dry pair, 37% → 0 on Bird Relay | 306,479 | 306,047 | 314,964 |
| Other strings → 0 | 286,519 | 286,095 | 333,993 |
| Body, Other strings, Room and String/body → 0 | 286,494 | 286,094 | 313,931 |

On Bird Relay's peak block, bypassing Room removes 20,037 shared instructions; removing Damping removes 19,029 voice instructions. The two effects have separate costs. Muting Other strings changes the audio but **does not lower the peak**: the open modes still update so a live mix change can reveal their accumulated motion. A naive bypass would lose those tails. Likewise, disconnecting modulation changes which strikes fire; the cost difference is not a measure of the matrix itself.

Replay order matters for exact counts. The bank runs each patch held, then edited. In an isolated comparison, entering Bird Relay directly from Shamisen changed the trace because a material switch resets the bed. Matching the original sequence restored all 192 counts. Compare aligned traces, not just peaks.

## CPU results

The starting point for the speed comparison is the corrected build at `68d4c0d`, not the original plugin with the note and allocation bugs. Replaying it reproduced the full set of 6,144 aligned instruction counts. Each row below includes the preceding changes.

| Four voices | Peak | Mean | Peak saved in this step | Arena (bytes) |
|---|---:|---:|---:|---:|
| Corrected build | 333,993 | 288,152 | — | 196,992 |
| Precomputed bridge weights | 328,873 | 283,283 | 5,120 | 196,960 |
| Contiguous waveguide reads | 321,064 | 276,762 | 7,809 | 197,088 |
| Separate pick and brush intervals | 318,419 | 275,000 | 2,645 | 198,560 |

**Bird Relay, edited, block 160** remains the most expensive block. Voice work falls from 271,413 to 255,839 instructions. Shared post-processing stays at 62,580. Every one of the 32 held and edited peaks drops by between 11,202 and 16,840 instructions relative to the corrected build. The trade-off is **1,568 extra arena bytes** and an 8-byte increase in the measured stack watermark, to 400 bytes. The packed image is 45,800 bytes.

**Bridge.** The loss and level for each of the five local modes are constants in the two instrument models. Computing their product at compile time removes a load and multiply per mode per frame. The measured saving is exactly 5,120 instructions at each of the 32 peaks. The independently tunable soundbox is unchanged.

**Waveguide.** Compute the fractional position once for the center and both finger taps. When all four center samples are valid and contiguous, read them from one base index. Otherwise retain the original wrapping and zero history. Checking the actual index matters when a bend reaches back into unwritten history. The first rewrite changed all 32 stereo hashes: the compiler grouped the cubic terms differently. Explicit fused differences restore the original rounding, including the special case at index one.

**Contacts.** The pick and return brush use the unwritten portion of the direct output buffer. A plain sustain reads a shared zero block. A short gate still interleaves both gestures in the original random sequence. A return brush starting above three times its cutoff cannot reach it in 128 frames (`0.994^128 ≈ 0.463`), so only the end of the brush and overlapping strikes need a per-sample cutoff test. The wood drive rounds at excitation, and the bridge and pick combine before the wood impulse.

The first sample-exact contact pass made the peak **worse** than the waveguide-only result, at 325,624. Moving the attack and release decisions out of the common loop lowered it to 318,419. The final contact change improves 31 of 32 peaks over the waveguide build. The exception is **Tide Clock, held**: 305,954 → 307,085 at a later release block. It remains below the 319,780 starting peak for that performance.

### Verification

The final rebuild reproduced the isolated plugin, ZIP and full instruction trace byte for byte. Against the corrected build, **6,104 blocks required fewer instructions, 40 were unchanged, and none required more**. The 95th percentile fell from 317,793 to 301,970.

| Optimized peak by active lanes | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|
| Koto, held | 100,246 | 157,953 | 215,660 | 273,395 |
| Shamisen, held | 90,912 | 151,573 | 212,282 | 272,971 |
| Bird Relay, edited | 128,265 | 193,950 | 256,011 | 318,419 |

Each voice count matched the corrected build's stereo output for the same chord prefix. All 48 four-second performances also matched the original float32 stereo hashes at neutral, halfway and maximum M6. The original bank contract is unchanged.

`make check` now also checks 2,600 blocks of direct, force and stereo output across both instruments and all five strokes. The ten contact cases were frozen on `68d4c0d` before the speed changes. An intentionally broken build skipped the return brush on early lifts and failed all ten. The real build passed all ten lifecycle tests, including those subtests, with no audio-time allocations.

Tracker CE checks a shared 2,100 µs real-time budget and can skip 32 subsequent updates after an overrun (`core/libs/Audio/synth_PolySynth.cpp`). Emulated ARM instructions are not clock cycles. Headroom with other parts and effects requires timing on hardware.

## Reproduce

From the STRUNG worktree, set `D` to a prepared Tracker checkout. Run the commands serially under the machine's heavy slot.

```sh
make -C strung DEPS="$D" check
PYTHONPATH=tools "$D/.venv/bin/python" -B strung/measure.py \
  build/strung/STRUNG.psyn build/strung/unstrung/Unstrung.zip \
  --profile build/strung/blocks.json
```

- Original image SHA-256: `5ffcfd68df4dc8ae14400055cbece359fd59c954d7b9ed712f3bd00ae03c3550`
- Corrected image before CPU optimization (`68d4c0d`) SHA-256: `7677fb7f9795dc607340ab235421ea8429e815b0dddc3caaf567ff9504fb6703`
- Optimized image SHA-256: `021d4ba4dfa46a38ca9e7b92f5da7d389eca0932f4b9e42da1f466a9f46355d5`
- Frozen contract: `strung/reference.json`, generated only from the original packed plugin and bank.
