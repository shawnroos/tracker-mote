# BOW: string-delay interpolation and stereo carry

`7b6b843` → `366405f`: **428,274 → 422,892 packed ARM instructions** per peak 128-frame block. The reduction of 5,382 (1.26%) cleared the 1% minimum twice. The peak stayed at block 15 on Broken Orbit with Grip +35 and Wood +40. This is 26.43% below the archived 574,816. The matched rack saved 2,994 instructions (0.36%). Neither result measures Tracker+ CPU time or playback headroom.

## What changed

The original delay reads moved each integer index back to the floating-point unit to recover the fractional lag. `__builtin_truncf` lets the M7 use `VRINTZ` instead. The rings, wrap logic and history checks are unchanged. The stereo loop keeps carry values local, saves only the last pre-insert pair for the next note and skips multiplication by unity when the tail is outside the fade region. One frame index marks the next chunk boundary, including short blocks. The sleep check still runs on every frame.

The combined forecast was 4,900–5,400 instructions. The earlier mixer-only trial (`bow-core/t1`) saved 4,209 against the same binary. Adding the fractional-lag change saved another 1,173 relative to that trial. Only the combination qualified. It does not establish a stand-alone delay gain.

| Measurement | Before | After |
|---|---:|---:|
| Init, two voices | 197,760 | 194,876 |
| Init, three voices | 294,797 | 290,484 |
| Init, three including dispatch | 298,150 | 294,321 |
| Broken Orbit, three | 428,274 | 422,892 |
| Broken Orbit release | 389,041 | 385,627 |
| Saved Broken Orbit | 418,772 | 413,350 |
| Size move | 294,793 | 290,480 |
| Rack Init | 742,413 | 739,850 |
| Rack Broken Orbit | 823,482 | 820,488 |
| Rack Broken Orbit including callbacks | 839,531 | 836,537 |
| Three-voice arena, bytes | 138,208 | 137,984 |
| Stress stack watermark, bytes | 720 | 608 |
| Plugin, bytes | 39,796 | 39,556 |

## Checks and limits

Three recorded reference runs and four retained measurements had zero spread. The clean original/final archive pair and the final commit rebuild reproduced their respective plugins and full measurement directories byte for byte. All 80 patches matched stereo and per-voice hashes. All 80 improved on peak, peak with callbacks, attack, note change and release. Init at two and three voices and the highest screened patch at three ran to sleep. All five comparison scenes passed with and without cache observation. Modeled rack fills fell from 14,645 to 14,172. The matched rack uses archived B3K ×3, TINES ×3 and BOW ×2, not three triads.

Checks included 1,031,808 sanitized interpolation reads, assignment and allocation refusal, metadata, patch compatibility, partial blocks, four-voice smoke, bank WAV and ZIP. The ZIP contains the original 20 presets. No independent holdout: selection and reporting use the same 20-block screens, which can miss later peaks. No installation or card changes.

## Rejected experiments

1. Mirrored history with one shared wrap check passed isolated interpolation tests but failed packed Init. On the first voice, speed, scale and rosin matched individually for 1,280 samples. GCC changed which factors it multiplied before the fused subtraction. Slip differed at sample 0, before any delay returned a sample. Left audio differed at sample 3. The diagnostic peak of 426,114 is not a qualifying measurement.
2. The combined change above was retained.
3. Preparing motion and grain in advance changed the multiplication order again. Speed matched for 1,280 frames on each voice, but the first scaled speed differed by one bit. Packed Init failed. The diagnostic peak was 423,168, already above the retained build.
4. Preparing the force and scrape terms in order matched Init but changed stereo or voice hashes for 48 of 80 presets. The peak rose to 437,439. This build also warned about a potentially uninitialized drive. Both staging variants were reverted.

The two consecutive misses stopped the round. At the retained peak, bow loading is complete but attack is only 23–29% through its rise. Skipping that rise is not valid. The fresh profile attributes 53,900 instructions to `Mode::advance` and 39,312 to `Radiation::process`. These are costs, not potential savings. Further gains are unknown; compare playback on the device before pursuing another pass.

## Evidence

Through confirmation: 1h 09m 24s elapsed, 28m 24s active, 5m 20s waiting for load and 35m 40s queued for the slot. One keep, two failed Init measurements, one rejection, no other outcomes. Serial execution, no agents, paid tools or judges ($0 external spend); session billing unavailable.

- Local ledger: `.context/compound-engineering/ce-optimize/bow-taps/experiment-log.yaml`
- Local evidence: `build/bow-taps/` (`trial1.log` through `trial4.log`, `first.log`, `diag.log`, `ramp.log`, `map2.data/`, `stage.log`, `pair2/`, `restored.log`, `restored/decision.json`)
- Verified plugin: `build/bow-taps/t2/BOW.psyn`, SHA-256 `1d99fb35389b66e59c84f4e9e36fcb6a4a4ac1dcbfe6389251f70703d20eac8c`
