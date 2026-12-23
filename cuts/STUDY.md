# How the cuts work

A scratch has two scores. The record hand decides which part of the sound passes the needle and in which direction. The mixer hand decides which parts you hear. Keep those movements separate. Stopping playback when the fader closes would make a chirp return on the wrong syllable.

## Sources and scope

- Kjetil Falkenberg Hansen, [The basics of scratching](https://www.speech.kth.se/~hansen/files/thesis/Hansen02_JNMR.pdf), *Journal of New Music Research* 31 (2002), especially §§4.3–4.5 and figures 5–10. The spectrograms distinguish the speed dip of a tear, the roughly 30 catches per second of one hydroplane, the hidden turn in a chirp and the rapid fader interruptions in a twiddle. The paper also describes disagreement about flare names and timing.
- Hansen and Bresin, [SMAC 2003, §2.1, Models of scratch techniques](https://www.csc.kth.se/~kjetil/files/papers/2003-SMAC-HansenBresin_Scratching.pdf#page=2). They tracked vinyl position and fader movement separately and used them to resynthesize scratches. One DJ's baby cycle took about 260 ms. The push reached peak speed early, the pull late. These are anchors for a playable model, not rules about every DJ.
- DJ Qbert, [Boomerang lesson notes](https://blog.artistworks.com/qbert-skratch-university-boomerang-scratch/). Boomerang depends on two-click flare and Aquaman vocabulary. A repeated two-click orbit alone is not a boomerang.

This is a study of the classic single-record families, not a claim that there is one canonical list. A name can describe a hand technique, a sound or a whole phrase. The timings below are design choices, not transcriptions of particular performances. No audio from the studies ships in the instrument.

## Playing scores

`F` is a push away from the cue, `B` a pull toward it. `|` means a slowdown almost to rest **without** closing the fader. A tap opens a closed fader. A click closes an open one and opens it again. The hidden wind-up or return of a one-way cut is omitted so the audible stroke lands on the note. Times assume Free, Speed 1×. Distances multiply the 120 ms default Travel and refer to one excursion, not total distance out and back.

| Family / move | Record | Fader at centre Space | Pass | Distance |
|---|---|---|---:|---:|
| Baby | F B | Open through the turn | 260 ms | 1× |
| Drag | F B | Same move, much slower | 530 ms | 1.15× |
| Forward / backward | F or B | Expose one direction only | 120 ms | 1× |
| Stab | Fast F, slowing | Shut after 66% | 95 ms | 1× |
| Chop | Steady F | Shut after 66% | 155 ms | 1× |
| Tear 1+2 | F B\|B | Open; the pull pauses halfway | 345 ms | 1.35× |
| Tear 2+1 | F\|F B | Open; split the push instead | 345 ms | 1.35× |
| Scribble | (F B) × 4 | Open | 275 ms | 0.29× |
| Hydroplane | F with 10 slip/catch pulses | Open, no direction changes | 340 ms | 2.2× |
| Chirp | Fast F B | Open for first 40% of push and last 40% of pull | 160 ms | 0.85× |
| Transform | F B | Start shut, three equally spaced taps per stroke | 480 ms | 1.8× |
| One-click flare orbit | F B | Click halfway through each stroke | 340 ms | 1.4× |
| Two-click flare orbit | F B | Click at thirds on each stroke | 420 ms | 1.75× |
| Twiddle / crab | Steady F | Two / four taps, spacing tightens slightly | 155 / 215 ms | 1.2 / 1.6× |
| Backspin | B to a stop | Open | 440 ms | 3.5× |
| Drill | (F B) × 6 | Hide the outer turns | 310 ms | 0.21× |
| Chirp flare | Chirp, then one-click orbit | First third chirp, rest orbit | 480 ms | 1.4× |
| 3+3+2 | Steady F | Open on eighths 1, 4 and 7 of the move | 520 ms | 2× |
| Late orbit | F B | Click 72% into each stroke | 360 ms | 1.4× |
| Tear flare | F\|F B\|B | Click once in each half-stroke | 460 ms | 1.85× |
| Brake | F to a stop | Open | 405 ms | 1.7× |
| Play | F | Open to end of source | WAV length from cue | Remainder |

An orbit applies the same figure to both strokes. A two-click flare yields **three** audible fragments per stroke, hence six in its orbit. The turn itself supplies the boundary between the third and fourth. Compare G with A: both can have six attacks, but a transform reveals strips of a moving sound while a flare removes pieces of one. Compare E with G#: the tear changes pitch at the break while the flare continues past it.

Other vocabulary worth distinguishing: the upper F is our gated variation of a tense-arm scribble, not a definitive Uzi score. A roll-tear adds fader work to the split stroke. Aquaman, boomerang and autobahn are compound phrases, not alternate names for this bank. Finger flicks such as lasers need a different release curve. The compound phrases named above are not included. Two-deck juggling and live input are outside this model.

## Marked strokes

`marked.h` measures the stylus position relative to the mark. The first frame uses position zero, an opening fader and a moving hand. No look-ahead or early note is needed. The far turns for Baby, Chirp and Crab use 37.5%, two thirds and 41% of their normal travel past the mark, respectively. The active part of a marked cut can extend before the mark. Out-of-file positions are silent. Near a file boundary, give the hand enough material on both sides or reduce Travel.

Directional strokes start on the mark and mute before the held reset. Backward and Backspin have negative initial velocity. For rubs, the first push skips the approach to an open point on its score; later strokes travel through that point. The held depth curve fixes zero and the far turn. Play traverses the available material in the selected direction. With Mark, both Release and Drop start their forward runout on the mark.

`mark_test.py` feeds the ARM image constant level on the left and a ramp through zero at the selected source frame on the right. Their ratio recovers position when the fader is open. This tests sample timing within the voice, not MIDI latency, audio output buffering, or the perceived onset of a quiet WAV.

## Implementation and limits

`score.h` defines the 24 techniques, including motion family, strokes per pass and loop, and Auto division. `gesture.h` selects the splice, applies the seeded hand and maps phase to position and gate through the Cue and Mark curves. `deck.h` scales position into a bounded window of the current interleaved PCM, interpolates both channels and fades the stylus near zero velocity. For ordinary strokes the position curve is a skewed smoothstep. Its slope sets the pitch. In Free, average pitch ratio scales with Travel × Speed until the WAV edge limits travel. The fader normally takes 22 frames to cross, with a shorter ramp at tiny divisions. A new strike takes over in 32 frames. This is variable-rate playback, not time stretching. Linear interpolation does not suppress aliasing on very fast pushes.

`transport.h` owns pass count, phase, held repeats and release. When a window changes at a boundary, it converts the overshoot using the old and new periods, even on two consecutive Free cycles. In sync, all 24 scores use the same phase clock. Each block advances phase by BPM / (15 × 44100 × steps) per frame, carrying fractional ticks across repeats. With Sync M1 set to Steps, each strike divides the Clock duration by the Speed ratio and snaps to the nearest division on a logarithmic scale. Speed cannot move the end of an in-progress synced strike. With Sync M1 set to Shape, Speed instead changes normalized record position x to x·speed / (1 + (speed−1)·x). This fixes both ends of travel, so the click times and the turn do not move. The rate menu follows CE 24e7d40, `core/interface/instrumentEditor/gInstrEdit.cpp` (lfoSpeedLabels), `core/source/mtSequencer_patternEdit.cpp` (seqlfoSpeedLabels) and `core/AudioEngine/ConstantValues/tempoSyncRateValues.h` (tempoSyncRatesOthers). The amplitude subset omits the five longest values. Use exact fractions instead of the rounded decimal constants.

Wear appends continuous controls 16–18. Both scratch and runout use the same reader. At zero the original interpolation path is unchanged. Otherwise `wear.h` reads a bounded neighbourhood in source frames. A repeatable surface texture and sparse 48-frame scuffs follow the file position. The stylus model uses local curvature for tracking stress. Preamp uses a biased cubic soft limiter with its idle output subtracted. These are musical approximations, not a calibrated cartridge or RIAA simulation. The surface is shared by stereo channels; groove and drive processing are per-channel. Neither model stores a WAV pointer. Live edits slew by at most 1/128 per output frame. New strikes use the patch immediately.

Feel samples the hand at attack, each new pass and each held boundary. A seeded sequence carries part of the previous stroke’s pressure into the next. Fader width shares some of that pressure and adds independent finger variation. The internal phase bend is zero at both ends and at the insertion point. The final pull uses the original strike’s hand. Neither the phase clock nor the source mark moves. Feel at zero, Play, Slip and audition do not advance the sequence.

Repeat is appended after Fine to preserve existing parameter IDs. Its default, Auto, sits after the 29 fixed divisions so the numeric settings for Follow, Free and all divisions stay unchanged. Auto reads the score’s repeatSteps at each held boundary. Play and Slip share a zero entry, meaning Follow. Follow uses the normal timing calculation, Free uses the gesture duration at the current Speed, and a fixed division overrides M1 Steps only for the held middle. The phase clock converts any overshoot into the new period at each boundary. The original step count and shape mode are restored for the final stroke. `repeat_test.py` exercises every setting on the ARM voice and changes the effective parameter twice within one note.

`plugin.cpp` wraps one voice in the Tracker CE sample-slot API. Note-off lets an in-flight phrase finish. On the last audible pass, the transport inserts whole cycles between the original entrance and ending. A fully faded repetition does not count as a pass. `middle.h` describes Cue cycles; `marked.h` describes Mark cycles. Round trips join at the far turn. Scribble joins on its second turn away from Cue, Drill on its third, and Chirp Flare at the far turn of the orbit. Straight strokes join halfway through the phrase. Their loop returns to that same position, with a 32-frame blend at moving joins. The hand retains phase overshoot and fractional clock ticks. Releasing finishes the current cycle and resumes the original score. Notes 84–107 then hand off to a separate forward reader in `performance.h`. Transient is a bounded heuristic, not a full-file analysis: it samples four points in each of 125 two-millisecond bins on both channels, ignores the initial 12 ms and looks for a peak above three times the recent envelope and an absolute floor. Narrow hits can be missed. A replacement file with a different pointer, length, stride or rate stops the current phrase. The next tap uses the new source. An empty slot plays the synthetic vowel from `vowel.py`. There is no input recording, firmware modification or SD-card write.

From the worktree root, with the repository's pinned Tracker CE SDK, Arm GNU 10.3 and Python environment available here or in the parent checkout:

```sh
make -C cuts all         # build/cuts/CUTS.psyn, provisional engine ID 716
make -C cuts check       # execute the packed binary with tools/emu (Unicorn)
make -C cuts demo        # key guide, Space examples and routine
make -C cuts perform     # held-note and exit checks, hold.wav and exits.wav
```

`DEPS=/path/to/Tracker` can point at another checkout with `third_party/` and `.venv/`. The test uses a positive ramp so the direction, fader silences and speed dips are observable in the output. Test again on a physical Tracker+ before release: verify ID availability, load and replace a WAV, play overlapping pads, sweep all six macros, check tempo sync and save/reload a patch with a user WAV. Emulation cannot prove hardware headroom or editor behaviour.
