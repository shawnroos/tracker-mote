# BOW: cavity verification and tape allocation limit

**Keep the [previous engine](bow-span-report.md) at 387,460 packed ARM instructions.** A faster tape path failed constrained voice allocation. A smaller alternative did not get a machine slot before the wall limit. This was one rejection, not a plateau. No installation or card changes.

## Cavity verification

The outstanding independent comparison passed 4,096 cases on `de41665`'s packed cavity code. It checked all 512 ring positions, four- and eight-byte alignments, pressure, moving taps, state and guards, including 532 mirror writes, 472 mirror reads and a negative control. The diagnostic ELF matched the packed text. The block 13 profile reconciled 387,460 instructions for Broken Orbit, including 23,424 for the cavity and 24,726 attributed to the delayed tape path plus 11,136 for cubic interpolation. See `build/bow-carry/retry.log` and `map13.data/`.

## Why the faster build was rejected

Trial 1 separated tape recording and lag updates from stereo interpolation in bounded 32-frame spans. It used the consumed left lane to hold the lag. The original guarded path remained available. The three-voice peak measured **382,270 twice**, 5,190 fewer (1.34%). Seven presets improved and 73 tied. The matched preset rack fell from 795,286 to 791,826. The packed audio comparisons, short blocks, 4,608 tape boundary blocks and 262,144 scalar stereo frames passed.

But the plugin grew from 41,312 to 42,104 bytes and the three-voice arena grew from 139,712 to 140,512 bytes. `bow/smoke.py` could no longer create voice zero in the constrained selection sequence starting at 72 KiB. The ten assignment-only resets had passed; they are not a substitute for constrained allocation. No clean-pair or additional Wear transition credit for this candidate. Evidence: `build/bow-carry/trial1.log` and `t1/`.

The second proposal shares one scalar fallback instead of retaining two. Its slot request expired after 40 minutes without acquisition, so it has **no measurement**. `build/bow-carry/deferred2.diff` applies cleanly to the restored engine. Test constrained allocation first on a retry, then replay the exact bank, transitions, complete releases and rack before considering a keep. Do not relax the 72 KiB gate.

All mutable engine headers matched `18389d9` after restoration. The retained image and its clean rebuild match: `build/bow-span/t2/BOW.psyn`, SHA-256 `1264de2d02c34d5a50b878466b7748994a06e9e76d9121c8bdf32726ad1d1082`. These are emulator counts, not hardware timings.
