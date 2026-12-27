# CUTS · Tracker+ CE

Play a scratch solo with one WAV. Tap **C** for a push and pull, answer with **F#** for a chirp, then hit **A** for a six-part flare. Go up an octave for variations. The keys never transpose the sample.

A tap plays the whole move. The next note takes over the deck. Velocity controls level. Try a loud vowel, a brass hit or the first word of a vocal. Use **Deck → Load WAV**, then move **M3 Mark** past any silence. An empty deck plays a built-in synthetic “ah”.

## First pressing · 32 presets

Start with **01 New Moon**, **09 Wah Patrol**, **17 Battle Cry** or **25 Carriage Bell**. Try the same three notes on each: tap **60**, hold **70**, then release **90** into the recording. Each patch plays all 24 moves and their playback partners. Mark, Clock (2 steps), Repeat (Auto), Exit (Drop) and the six macro assignments work the same way throughout.

| Numbers | Collection | Recordings |
|---|---|---|
| 01–08 | Airwaves | Universal newsreels from 1957 and 1958. Tracks 02–03 are modern radio performances. |
| 09–16 | Wax | Wah guitar, staccato trumpet and National Jukebox jazz |
| 17–24 | Voices | Shouts, singing, laughter, beatbox and Edison recordings |
| 25–32 | Objects | A typewriter, doorstop, train, camera, hinge, phone, springs and cash drawer |

**Private audition build.** The packed engine and saved patches were tested in an ARM emulator, not on a Tracker+. Back up the card, check for a conflicting engine ID (716), and read `START HERE.txt` in the ZIP. Keep each WAV at the path the patch uses. If you hear the synthetic vowel instead, check `System/Synths/Samples/CUTS/`.

The ZIP includes `Credits.txt` and `bank.json`. The Citizen DJ selections are public domain in the US. Freesound cuts are from CC0 HQ MP3 previews, not original lossless files. The software licence does not cover the recordings.

## Put the attack on the beat

Set **Deck → Start → Mark**. All 24 scratches and their play-through partners now open on the same source frame. Leave Start on **Cue** for the original window-based bank.

1. Hold **B · 59**, just below Baby. It repeats up to 200 ms of the WAV at its original speed. Clock, Space and Reverse do not affect this preview.
2. Move **M3 Mark** until you hear the start of the syllable or hit. Use **Deck → Fine** (±100 ms) to adjust the position. The preview picks up changes on each repeat. The Deck Mark readout shows the saved position in seconds, including Fine. Leave M3 at neutral when editing the saved value.
3. Play Baby, Chirp and Crab without moving the mark. The needle starts at the marked sound on note-on. Baby pulls back across it, Chirp hides the turn, and Crab opens its first finger there and resets in silence. Travel and Push change the approach on subsequent strokes, not the first attack.

The upper partners return to the mark for **Release** (accelerate) and **Drop** (normal speed). **Transient** still looks for the next attack. Fine and the B preview apply only in Mark mode.

Try **Backward** or **Backspin**. These start on the mark and move into the audio **before** it. Choose a mark with sound on both sides. Beyond a file edge the stylus goes silent. Reverse flips the scratch direction around the mark, not the direction of the playback tail.

For a groove comparison, run `PYTHONPATH=tools python cuts/beat.py build/cuts/CUTS.psyn vocal.wav 1.725` after building. Replace 1.725 with the attack time in seconds in a 44.1 kHz 16-bit vocal. Leave at least 320 ms before it and 680 ms after it. In `mark-beat.wav` and `mark-dry.wav` each pair plays one bar with a separate lead-in per cut, then one bar with a shared mark. Baby at 0:00, Chirp at 0:04, Crab at 0:08, then two bars together in Mark mode at 0:12.

## How to play a hold

Use **Clock → 2 stp** at 120 BPM. Clock and Repeat show Tracker steps as **stp**. Speed spells out the unit. Start with Push at 50% and Passes at 1.

| Move | Stop | Scratch then play | What repeats while held |
|---|---:|---:|---|
| Baby | C · 60 | C · 84 | A shorter rub over the outer part of the word |
| Chirp | F♯ · 66 | F♯ · 90 | Two quick chirps per cycle |
| Two-click Orbit | A · 69 | A · 93 | A tighter orbit with two clicks each way |

Try these three first. Tap and release **before the turn** for the original cut. Hold past the turn to insert a loop between the push and pull. Lift to finish the current loop and play the final pull once. A new note always takes over immediately. On the Tracker, use OFF or a gate to release a sequenced hold.

**Time → Repeat** starts on **Auto** in a new patch. Hold a key to hear its own rhythm. Go up two octaves for the same rhythm followed by playback. Only the middle changes: taps, the opening stroke and the final pull keep their timing.

| Auto repeat | Gestures |
|---|---|
| 1/16 · 1 step | Forward, Backward, Chop |
| 1/8 · 2 steps | Baby, Stab, Scribble, Chirp, Crab, Hydroplane, 3+3+2, Twiddle, Brake |
| 1/4 · 4 steps | Tear 1+2, Tear 2+1, Transform, One-click Orbit, Two-click Orbit, Drag, Backspin, Drill, Chirp Flare, Late Orbit, Tear Flare |
| Follow | Play / Slip |

Choose a division to override Auto across the whole bank. Return to **Auto** at the end of the list to restore the key rhythms. **Follow** uses Clock and M1. **Free** uses the gesture’s natural timing scaled by Speed. Changes take effect at the next loop boundary. A synced repeat times one complete cycle, not each click or finger. M1 Steps does not shift a fixed rate, but M1 Shape still bends the motion.

Try Clock **4 stp**, Speed **1×**, Repeat **1 stp**. Hold Baby, switch Repeat to **1/2 stp**, then lift. Hear the rub double in speed before the long pull returns. At 120 BPM the loop goes from 125 to 62.5 ms. M6 still controls Clock. To control Repeat with a positive macro amount, set its base to Follow and assign it in place of Clock.

In Cue mode with Repeat on Follow, the turn for these three moves is at 125 ms, and each loop adds 250 ms. For a scratch that runs into the sample at 750 ms, strike the play-through key, then release around 500 ms. The exact point where the loop begins depends on the move.

**Hand → Feel** varies each scratch without moving the marked attack or changing the repeat length. Leave it at **0%** (default) for identical takes. Try **35%** for a light touch or **85%** for a looser hand. Tap Baby four times, then hold it to hear the push and pull change. On Crab, listen to the gaps between fingers. Scribble keeps a tighter range. Play, Slip and mark audition stay literal.

**Deck → Exit** chooses what happens on the upper 24 keys:

- **Release:** let the record accelerate from the final position to normal speed in about 16 ms.
- **Drop:** start the WAV from Cue at normal speed.
- **Transient:** start at the next clear attack within 250 ms after Cue, or use Cue if none is found. This works best on separated hits.

Playback runs forward to the end of the file. Reverse affects the scratch, not the playback direction.

Run `make -C cuts perform` for two comparisons. In `build/cuts/hold.wav`, each group plays tap, hold, then hold into playback. Baby starts at 0:00, Chirp at 0:03, Two-click Orbit at 0:06. In `build/cuts/exits.wav`, listen for Release, Drop and Transient on the same two-part sound.

## Four rows, one sample

**60–83** stop after the cut. Play the same key **two octaves higher (84–107)** to let the sample run after the cut. All other notes repeat the 24 stop keys except 59 in Mark mode. Use a chromatic pad layout with a 12-semitone row offset to put the two versions in the same column. No key editor or bank switch.

| Key | Classics · 60–71 | Variations · 72–83 |
|---|---|---|
| C | Baby: push and pull | Drag: slower, wider rub |
| C# | Forward: push only | Play: whole word from Cue |
| D | Backward: pull only | Backspin: long reverse slowdown |
| D# | Stab: fast attack, hard cut | Chop: steady push, hard cut |
| E | Tear: one push, two pulls | Tear: two pushes, one pull |
| F | Scribble: four quick rubs | Drill: six gated rubs |
| F# | Chirp: hide the turn | Chirp into a one-click flare |
| G | Transform: six taps | Three taps in a 3+3+2 rhythm |
| G# | One-click orbit | Late click on each stroke |
| A | Two-click orbit | Tear with a flare on each half |
| A# | Crab: four finger taps | Twiddle: two finger taps |
| B | Hydroplane: ten catches | Brake: slow to a stop |

### What changes while you hold

- **Baby and Drag** pull back partway. Drag covers more of the word. **Tears** keep the split on the same stroke as the tap.
- **Scribble and Drill** settle into four and six short rubs. Drill hides the outer turns. **Chirp Flare** alternates a chirp with an orbit.
- **Orbits, Transform and Tear Flare** keep their click or tap patterns over shorter travel.
- **Forward, Backward, Stab, Chop, Backspin and Brake** reset the record behind a closed fader. Stab doubles up. **Hydroplane** catches seven times per loop.
- **Crab** plays one four-finger roll. **Twiddle** plays two pairs. **3+3+2** keeps the same accents as the record changes direction.
- **Play (73)** loops the middle half of the remaining WAV in Cue, or returns to the marked beginning in Mark. **Slip (97)** uses a shorter section set by Travel before playing out. Use Drop to hear the whole word again.

## Six macros

| Macro | What to play |
|---|---|
| M1 Speed | Turn right for faster cuts. Move continuously in Free or snap to Tracker divisions in Steps. |
| M2 Travel | 15–960 ms. Cross more of the word in the same time to raise pitch. Each gesture scales this distance. Play (73) uses the full remainder. |
| M3 Mark | Set a window start in Cue mode or the sound to land on in Mark mode. The last 15 ms stay available. |
| M4 Push | Spend 25–75% of each round trip pushing. The longer the push, the quicker the pull. |
| M5 Space | Turn right for more silence between sounds. Centre keeps the original cut. Left joins the sounds on fader cuts. |
| M6 Clock | Free, then 128 steps down to 1/64 step. Sets the centre division for M1. Leave the base Clock at Free for the full macro range. |

## Wear

All three controls start at **0%**. Try one at a time on the same hold, then try **Vinyl 55%, Needle 45%, Preamp 65%** together.

- **Vinyl** softens the top end and adds surface noise and small scuffs. They stay in the same spots on the WAV. Scratch across one and hear it again on the return.
- **Needle** roughens bright consonants more than smooth vowels. It does not add noise to silence.
- **Preamp** pushes peaks into a soft, uneven overload. Lower Volume to balance the output without changing the drive.

Wear affects the scratch and forward playback. It sits before the fader, so closed cuts stay quiet. Hold B in Mark mode to check the original audio without wear. All three controls respond during playback.

## Choose how M1 plays

- **Time → Clock → Free** (default): M1 changes speed continuously from ¼× to 4×. Synced middles keep their own duration.
- **Time → Clock → any division**, **Sync M1 → Steps** (default): M1 snaps to the nearest Tracker division. At neutral Speed, set Clock to **2 stp** and sweep M1 left to right: **8 → 6 → 4 → 3 → 2 → 3/2 → 1 → 3/4 → 1/2** steps. At 120 BPM, centre is 250 ms. Halfway to the right is 125 ms. The duration is set on the next strike or held loop. The sweep stops at the ends of the Tracker list.
- **Time → Sync M1 → Shape** with a division selected: keep the duration fixed. Turn M1 right to rush past the cue and slow down at the far end. The fader clicks stay in place.

Use pattern CC A for M1 and CC F for M6. The Hand editor shows Speed against the saved Clock setting; the actual strike uses the macro-adjusted values.

The selected division times **one complete gesture**, not one click. A two-step chirp and a two-step flare finish together. Repeat sets the length of the held middle independently. A step is a sixteenth note, so at 120 BPM one step lasts 125 ms. The smallest fractions sound more like percussion than separate cuts. Sync follows tempo changes from the strike, not the song position. It does not delay your tap to the next grid line.

### Play the gaps

On a one-click orbit, the fader closes twice. At centre, each gap takes about 26 ms. At 95% Space each takes 120 ms, but the record still completes its trip in 340 ms. On a Baby, turn past centre to silence the slow turns. On a Tear, the gaps follow the split stroke. The straight Play key ignores Space.

Space and Volume respond during playback. Speed responds live in Free and Shape. Travel, Mark, Fine, Push, Feel and synced timing update at the next held loop or strike. Other controls apply to the next hit. The four editor sections hold the base settings: **Deck** (WAV, Start, Mark, Fine, Reverse, Exit, Volume), **Hands** (Speed, Travel, Push, Space, Feel), **Time** (Clock, Repeat, Sync M1, Passes, Fade) and **Wear** (Vinyl, Needle, Preamp). Reverse flips the record direction without reversing the fader pattern. Passes repeats the move up to four times. Fade sets the level lost on each repeat. Only the final audible pass can sustain; the middle does not apply more fade. At 100% Fade the first pass is the only audible one, so it holds and drops into playback just like Passes 1.

- **Double time, same pitch:** in Free, double Speed and halve Travel. Try C at 2× and 60 ms.
- **Echo without a delay:** set 1 step, Passes 3, Fade 45%. Hit F# once. Cut it short with D.
- **Call and response:** alternate the upper C# with the lower F# and A. In Free at 1×, C# plays the original word at its natural rate.

After `make -C cuts demo`, open `build/cuts/routine.wav` for four bars at 96 BPM or `build/cuts/keys.wav` for the dry vowel at 0:00, classics at 0:01–0:12 and variations at 0:13–0:24. The routine adds drums. `build/cuts/space.wav` plays Orbit, Baby, Tear and Transform at 0%, 50% and 95% Space.

Run `make -C cuts orbit` and open `build/cuts/orbit.html` for an A/B comparison of Free, Steps and Shape on the same one-click orbit.

## Compare wear

Run `PYTHONPATH=tools python3 cuts/wear_demo.py build/cuts/CUTS.psyn path/to/vocal.wav 1.725 build/cuts/wear-gallery` from the worktree root in the emulator environment. Replace 1.725 with the attack in seconds. Use a 44.1 kHz, 16-bit file with 320 ms before and 680 ms after the attack. The six WAVs each play the same phrase at 0:00 clean, 0:03 Vinyl, 0:06 Needle, 0:09 Preamp and 0:12 combined. Solo controls are at 90%. The demos match RMS levels; the plugin does not normalize your audio.

## Compare hold speeds

Run `PYTHONPATH=tools python cuts/repeat_demo.py build/cuts/CUTS.psyn vocal.wav 1.725 build/cuts/repeats` with the same source format and attack time as the groove comparison. Each of the 24 WAVs uses the same mark. At 0:00 hear a normal and slow tap. At 0:02 the middle repeats in eighths, at 0:04 in sixteenths. At 0:06 a single note switches from eighths through sixteenths to thirty-seconds. At 0:08 drums come in and the upper key drops into the vocal.

## Audition your own stems

From the worktree root, use the same Python environment as the emulator. Supply three mono or stereo 16-bit PCM WAVs with at least 720 ms of sound each:

```sh
PYTHONPATH=tools python cuts/listen.py build/cuts/CUTS.psyn vocal.wav drums.wav melody.wav
```

- **stems.wav**: vocal at 0:00 (Tear, Crab), drums at 0:07 (Transform, 3+3+2), melody at 0:14 (Late Orbit, Twiddle). Each section starts with the clean sample. Each cut plays as a tap, a hold, then a hold into Drop.
- **all-cuts.wav**: every play-through key from 84 to 107, 1.5 seconds each. The source changes every eight keys, at 0:12 and 0:24.

Both files stay in `build/cuts/`. The renderer selects a 700 ms excerpt and mixes it to mono. The plugin itself plays stereo.

## Rebuild First pressing

Use a fresh output folder, never the card. For each entry in `sources` in `cuts/crate.json`, save the bytes from `url` as `build/cuts/crate/raw/<id>` without an extension. Each record selects a source, hand, gear profile and Travel setting. `source_frame` is the mark in the download; `cue` is its position in the trimmed WAV. To adjust a mark without changing the WAV, shift both by the same number of frames. The preparation script checks each SHA-256 before using ffmpeg. The source frame is relative to the downloaded excerpt after conversion to 44.1 kHz, not the full session or disc.

From the repository root, with the SDK, emulator and ffmpeg installed:

```sh
make -C cuts bank
make -C cuts bank-check
```

`bank` writes `build/cuts/crate/press/CUTS-32.zip`. Pass the same absolute `PRESS=/path/to/output` to both commands for another destination. `bank-check` opens that ZIP, checks the saved cue against the source recipe within half a frame, and exercises all 48 pads per record. It checks the reverse strokes for energy before the playback tail starts. These checks do not replace a listening pass.

The builder reads the packed engine metadata, writes the native patches and reloads them through the firmware model. It renders a 14-second comparison per patch: the edited record from its mark, taps at 3 s, held Baby at 5 s, Chirp into playback at 6.5 s, then a beat with M2 going from −25% to +25% at 10 s. The record at the start is dry PCM. Only the last four seconds add synthesized drums.

See [the cut study and build notes](STUDY.md) for sources, scores and verification.
