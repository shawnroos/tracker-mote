# BOW: cavity delay experiments

**No change to the [previous engine](bow-next-report.md).** Both candidates changed Init stereo samples. Each counted as zero usable gain, triggering the two-miss stop. Both were reverted. The highest peak in the 80-preset screen stayed at 490,344 packed ARM instructions per 128 frames (0 saved, 0%). A keep required at least 1% twice, or 4,904 instructions on this baseline, and exact audio.

## Opportunity and results

The debug build matched the packed ARM text. Source mapping accounted for all 490,344 instructions at Broken Orbit's peak and all 327,846 at Init's. About 21,012 mapped to the two cavity reads and 12,744 to the rest of the cavity. This is approximate attribution, not potential savings. Wood moves Size during the stress scene, so caching a fixed delay does not cover the peak.

1. **Separate cavity reads and writes.** The shortest round trip is over 38 samples and the longest is under 442 in a 512-slot ring. A 32-frame chunk therefore reads only earlier history. The estimated saving was 5,000–11,000 instructions. The packed image failed Init before scoring. An eight-block diagnostic reached 483,991 on Broken Orbit, 6,353 fewer, but it did not pass the audio check and was not a bank measurement.
2. **Restore the original bow arithmetic in source.** The estimated saving was 5,000–7,000 if rounding could be preserved. The recompiled image again failed Init before scoring. The cause of this second mismatch is unresolved.

## Why a cavity change affected the bow

In trial 1, the first Init voice's bow slip differed by one float step at sample 0. Pickup differed at sample 56, left output at 70 and cavity pressure at 223. GCC had regrouped the products feeding slip. A diagnostic emulator hook restored the old grouping: all 1,280 sampled values per monitored signal agreed on the first voice of Init and Broken Orbit. A longer probe still found a tone coefficient difference on Mains Hum at sample 512. These diagnostic runs cannot qualify a plugin. Only unmodified packed runs count.

For a future round, isolate adjacent-tap address calculations in the existing loop before attempting more scheduling changes. The benefit is unknown. No change to stereo, precision, voice count or release length is acceptable.

## Verification

A fresh build from `9c34589` (engine `ea165ca`) reproduced the original 38,956-byte plugin and the complete bank and tail measurement directory byte for byte. Three identical reference runs had zero spread. One fresh run after restoration matched them exactly; the comparison did not clear the threshold. No holdout or device timing. No card changes.

Two measurement errors, none kept, not selected, inconclusive, deferred, censored or timed out. Through confirmation: 13m 51s elapsed, including 2m of load wait. No paid tools, agents or judges ($0); session billing unavailable. Local evidence: `.context/compound-engineering/ce-optimize/bow-space/experiment-log.yaml` and `build/bow-space/` (map7, trial1, trial2, contact1, order1, broken1, more1 and restored logs). Verified image: `build/bow-next/t7/BOW.psyn`, SHA-256 `b824704cf3d58556fb6853c64836da85253fe933dfe60daff9e09a34368d33bd`.
