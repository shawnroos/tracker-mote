# TINES · tine electric piano

A four-voice Tracker CE prototype. Every note is synthesized. No samples, sample
slots or external banks are needed on the instrument. The provisional Tracker
type is 711. Check for conflicts with installed plugins before installing.

Start dry. Play G3 (MIDI 55) at velocities 40, 80, then 120. Listen to the
attack change and the hard note mellow as it rings. **Hammer** changes the
next strike. **Chime** tilts the high modes and treble; **Bloom** brings up
the tone bar. **Bark** moves the pickup closer and adds drive. **Float** adds
stereo tremolo, and **Hold** extends the ringing and release.

## Performance bank

Run `make -C tines DEPS=/path/to/Tracker bank` in this worktree. The
prepared checkout must have CE's factory patches, the 10.3 Arm toolchain
and the Python environment with Unicorn. Outputs:

- `dist/TINES-0.1.0-rc4.zip` plus its SHA-256 checksum: the performance
  build, sixteen patches, a quick-start guide and licensing.
- `build/tines/TINES-Bank.wav`: 80 seconds, five seconds per patch in file
  order. The same dry MIDI phrase drives each sound. Patch volume is
  matched on the host before serialization. No per-note leveling.
- `build/tines/TINES-Matrix.wav`: patches 13–16, ten seconds each.
  The same five-second phrase plays with all sends disconnected, then
  with the programmed sends. Each pair is matched for RMS level.
- `build/tines/TINES-Metallicity.wav`: 01 Stage 77 at 0%, 25%, 50%, 75% and
  100% Tines, five seconds per pass, matched for RMS level.
- `build/tines/bank/`: individual patches and host previews. Only the
  ZIP is an install bundle. See `START HERE.txt` inside it.

This bank uses **Human, Touch, Bark, Hold, Float, Age** in that order.
Touch is bipolar; the others add to the sound. M1 starts on the grid.
Human never shifts isolated notes. Use Touch for harder felt and more
bell, Bark for pickup and drive, Hold for sustain and damper travel,
Float for chorus and tremolo, and Age for tape, wear and slow pitch motion.
The regular development build described above retains the original six
assignments. The bank and its engine share the performance layout.

### Bent Metal · 17–24

`make -C tines DEPS=/path/to/Tracker bent-metal` builds a separate
`dist/TINES-Bent-Metal.zip` for the RC4 performance engine. It contains
only the guide, license and eight patches, not another copy of TINES.
The original bank stays at 01–16. See `bent_metal.py` for the settings,
velocity and pressure assignments, and 120 BPM scores.

- `build/tines/TINES-Bent-Metal.wav`: eight seconds per patch, each with
  its own playing example. The renderer sets one gain per example.
- `build/tines/TINES-Bent-Metal-Keys.wav`: the same five-second phrase at
  actual patch volume, calibrated with the same limits as patches 01–16.
- `build/tines/TINES-Bent-Metal-AB.wav`: that phrase twice for each patch.
  Only the four matrix sources' sends change, from off to programmed;
  both takes are matched for RMS. Other controls stay in place.

### Found Objects · 25–32

Run `make -C tines DEPS=/path/to/Tracker found-objects` to build
`dist/TINES-Found-Objects.zip` for the RC4 Human engine. Like Bent Metal,
this adds eight patches without replacing the plugin. No samples or pedals
are needed. See `found_objects.py` for the patches and four-bar scores.

Play `build/tines/TINES-Found-Objects.wav` for the performances. The
`-Keys.wav` and `-AB.wav` reels use the same comparisons as Bent Metal.

| Start | Patch | Playing cue (middle C = C4) |
|---|---|---|
| 0:00 | 25 Milk Bottles | Tap a high melody. Hard hits bring out the glass rim. |
| 0:08 | 26 Radiator | Hold a low fifth for the valve rattle. |
| 0:16 | 27 Fence Wire | Pluck A2 and leave space for the pitch to rebound. |
| 0:24 | 28 Copper Pipe | Let D3 and A3 ring together. |
| 0:32 | 29 Cutlery | Scatter staccato semitones around C5. |
| 0:40 | 30 Oil Can | Use note-offs to pop the lid back out. |
| 0:48 | 31 Loose Spring | Alternate taps and long holds on C3. |
| 0:56 | 32 Broken Clock | Hold D4, then retrigger a step late. |

### Timber · 33–40

`make -C tines DEPS=/path/to/Tracker timber` builds `dist/TINES-Timber.zip`
for the RC4 Human engine. The eight patches use the hammer, key noise and
moving pickup without pedals or samples. See `timber.py` for the settings
and four-bar scores.

Play `build/tines/TINES-Timber.wav` in the order below. Compare identical
notes at patch volume on `TINES-Timber-Keys.wav`, or listen to the matrix
sends off and on at matched levels on `TINES-Timber-AB.wav`.

| Start | Patch | Playing cue (middle C = C4) |
|---|---|---|
| 0:00 | 33 Rosewood | Roll a low fifth and accent the top note. |
| 0:08 | 34 Bamboo | Play A3 and E4 in short pairs. |
| 0:16 | 35 Thumb Piano | Alternate thumbs, accenting the offbeats. |
| 0:24 | 36 Music Box | Repeat a broken chord an octave lower. |
| 0:32 | 37 Woodblock | Program one-step notes and quieter ghost hits. |
| 0:40 | 38 Balafon | Hit the same low note softly and hard. |
| 0:48 | 39 Rain Sticks | Hold a high third and let the two keys scatter. |
| 0:56 | 40 Talking Wood | Alternate taps and half-second notes to shape the vowel. |

### Six more collections · 41–88

Run `make -C tines DEPS=/path/to/Tracker miniatures` to build all six
patch-only ZIPs and their 32-second pieces. For a single bank and its
three audition reels, replace `miniatures` with the target below.

| Slots | Target | Piece | Try this |
|---|---|---|---|
| 41–48 | `backline` | Room Tone | Repeat a voicing softly and hard. Listen to the key return. |
| 49–56 | `low-end` | Night Bus | Play below C3. Leave gaps before octave accents. |
| 57–64 | `plucked` | Catgut | Alternate muted and ringing notes. |
| 65–72 | `machines` | Shift Change | Hold for a bar, then retrigger one step late. |
| 73–80 | `organisms` | Dusk Chorus | Stagger the notes of a long chord. |
| 81–88 | `broken-physics` | Free Fall | Release a chord one key at a time. Listen at 0:08 for Exit Choir. |

Each `dist/TINES-<Bank>.zip` includes a timed playing guide and eight patches
for the Human engine, with no replacement plugin. In `build/tines/`, play
`TINES-<Bank>.wav` for four bars per patch, `-Keys.wav` for a shared phrase
at patch volume, and `-AB.wav` for level-matched pairs (matrix off, then on).
The pieces in `miniatures.py` use all eight decoded patches from their own
collection. Each part is rendered separately on the host, then mixed with
gain and stereo placement. These are not live multi-engine benchmarks.

### Tine balance

Use **Resonator → Tines** to change the metallic ring without changing
hammer hardness, pickup position or key noise. At 0% only the extra bending
modes are muted. The pitched body still sounds. At 50% you hear RC3's
new voicing. Above 50% the ringing partial gets louder and lasts longer
without extending the short clang. Try 20% on
Felt Room or 80% on Stage 77. To bring out the ring on harder hits, assign
Velocity to Tines with positive depth. The six performance knobs stay free.

### Modulation matrix

Start with **01 Stage 77 → Tine → Env 1 > Tines**. Turn it to +45% and
strike G3. The metal comes forward at the attack, then recedes. Open
**ENVs** and lengthen Env 1 Decay. Try −45% to soften the attack instead.

As in TRASH, choose the sound property first. Its four signed amounts sit
directly below it. Zero reads **Off**. Sources can reach every destination
at once, and multiple sources add before the destination is limited.

| Tracker tile | Control and sends |
|---|---|
| Hit | Bell |
| Tine | Tines, Decay |
| Pickup | Proximity, Offset, Drive, Treble |
| Amp | Volume (Level), Pitch range (Pitch) |

Pitch range is ±25 cents, ±2, ±12 or ±24 semitones at full depth. Other
destinations use fractions of the control range. Level moves voice volume
before the shared effects. Decay changes damping; it cannot restore energy
already lost. Tines and Bell act on the live fork, not on hammer hardness.

- **ENVs**: two independent ADSR, AD or AR envelopes, each with Loop.
  AD finishes its stroke after an early lift; AR holds at full depth.
  Loop repeats without a hold until key-up, then releases. The damper
  still governs how long the voice is audible.
- **LFOs**: sine, triangle, rising/falling saw, square or sample and hold.
  Select bipolar (−1 to +1) or unipolar (0 to 1). Sync = Free uses Rate
  in Hz. Step lengths follow tempo, not song position (one step = 15/BPM
  seconds). Retrig = Note restarts on the actual, possibly delayed strike.
  Free keeps phase on that voice, pausing while it sleeps.
- **13 Tine Bloom** layers two envelopes. **14 Answer Back** moves pickup
  geometry and drive together. **15 Pendulum** mixes a four-step pulse
  and slow pitch drift. **16 Cut Steps** combines a looping envelope with
  a square LFO and sample and hold.

RC4 appends 59 controls after the 39 RC3 parameters. Patches 01–12 and
older patches use zero matrix depth by default. The old Motion controls
remain independent at the bottom of ENVs and LFOs:

- **ENVs → Env > tone** starts above or below Pickup → Treble and
  returns to it. Zero is neutral. Env decay sets the half-life in ms.
- **LFOs → LFO rate** runs a sine from the actual hammer strike.
  LFO > pitch sets peak deviation in cents; LFO > tone changes brightness.
  Both depths start at zero on the dry instrument.
- Each patch adds two native Velocity destinations and two Pressure
  destinations (except Night Ferry, which has one velocity send). See
  `sounds.py` for amounts. CE routes the incoming note velocity before
  Human varies hammer strength. Pressure needs a source of polyphonic
  aftertouch. CE does not expose a separate Pressure tile on Tracker.
  The host previews use the programmed velocity routes and no pressure.
- The tremolo and chorus still have separate clocks for the summed part.
  Tape and compressor now share **Dynamics** to keep nine sections.

The build checks all patch fields with CE's nanopb decoder, renders each
patch through the same host code and tests each source separately. It also
runs four notes through the packaged ARM code per patch. Tests replay
CE's final control values; they do not test physical aftertouch or device CPU.

## Human · chord touch

Set **Hammer → Human** before the next chord. At zero, note events pass
straight through. One outside note stays on the grid, usually the bass.
The control blends between these gestures on four-note chords:

| Human | Gesture | Spread | Max velocity change |
|---|---|---|---|
| 25% | A tight chord with a little space between fingers | 12–15 ms | ±7 |
| 50% | One accented note leads, three answer together | 29–38 ms | ±14 |
| 75% | Two close pairs, with weight on the answering hand | 52–70 ms | ±21 |
| 100% | All four notes roll out in sequence | 90–116 ms | ±28 |

The velocity changes affect the hammer, not the gain. They taper near the
velocity limits. Fingers also release at different times.

Notes must arrive on the same patch before the next audio block (128 samples,
about 2.9 ms). Single notes and rolls already split across blocks pass through
unchanged. Timing changes in whole blocks. A cut before a delayed strike
cancels that note, so keep gates above 120 ms for full rolls. The gesture
varies with voicing and playing history, not a wall clock. No tempo sync.
The plugin collects at most 16 pending notes across patches, four per patch.
Uncollected notes play immediately.

- `make -C tines human` renders the same dry four bars at 0, 25, 50, 75 and
  100% to `build/tines/human/`. Each chord starts with identical velocities
  across its four notes. Each 11-second pass uses one RMS adjustment.
- `make -C tines human-arm` builds and smoke-tests the performance
  variant at `build/tines/human-arm/TINES.psyn`. The regular build keeps
  M1 Hammer and all six original assignments. Both expose Human in the
  editor and default to 0%. They share ID 711: **do not install both**.
  As for other ARM targets, supply `DEPS` if using a separate SDK checkout.

## Stage and Suitcase

- **Stage** is the default. Set Amp → Suitcase to zero for a direct sound.
  Hammer → Key knock defaults to 7% and Tine → Key return to 8%. Both
  follow strike strength. Set both to zero for silent mechanics without
  changing the tine attack or damping time.
- **Suitcase** is a continuous blend, not a preset change. Try Suitcase 100%,
  Preamp 44%, Tremolo 67%, Speed 3.38 Hz, Stereo 100%.
  Preamp pushes the shared amp, while Pickup → Drive acts per note.
  Stereo at 0% pulses both sides together, 100% moves between them.
- Try repeating the top note over a held three-note chord. Give the key
  a short release before the second strike. Damper grip governs how
  quickly the felt seats and how much energy is left when you play again.

## Effects

The four effects are off by default. They process the whole chord in the
order below. Set the first control in each section to zero to bypass it.
Use the Tracker send for reverb. These models are not circuit replicas.

| Section | What to listen for |
|---|---|
| Chorus | Two 256-stage bucket lines with opposite clock sweeps. Cubic interpolation smooths the input and output between clock ticks. Rate and Depth change the wobble; Delay sets its centre. Dirt drives the input harder and darkens the delayed signal. |
| Trem | Speed sets the pulse. Chop squares it off. The lamp rises faster than it falls. Lamp grit softens the peaks; Stereo moves from a mono pulse to alternating sides. |
| Tape | Tape drive rounds off peaks. Wear adds low-end emphasis and rolls off treble. |
| Comp | Squeeze lowers the threshold and adds makeup gain. Attack lets more or less hammer through. Recovery controls how long the chord takes to swell back. Both channels share one detector. |

For the combined demo use Chorus 64%, Rate 0.77 Hz, Depth 76%, Dirt 84%;
Tremolo 53%, Speed 3.24 Hz, Stereo 96%, Chop 81%, Lamp grit 79%;
Tape drive 53%, Wear 74%; Squeeze 63%, Attack 3.4 ms, Recovery 240 ms.
Leave other parameters at their defaults.

## Model

The RC3 model retains the RC2 parameter IDs, effects and macros. The same
patch values now drive a different physical model. Keep RC2 for exact recall.

- The hammer compresses a one-sided quadratic spring with loss. Its speed
  responds to the contact force and the moving tine. Five hardness regions
  influence the duration along with velocity, Hardness and individual wear.
- Only the tine is struck. The tone bar receives and returns energy through
  a rotation of the velocity/displacement pairs. Tone bar sets coupling;
  Beat detunes the bar. Stored energy adds loss to the tine once per block,
  so loud notes settle more quickly without a second volume envelope.
- Two additional modes follow spectral peaks from the unreserved strikes.
  Around G3 they sit near 2.53× and 7.26×. The short mode fades out and is
  replaced by a high partial near 20× in the bass. Ratios and lifetimes
  are voicing approximations, not a mechanical identification of each peak.
- All tine modes contribute to the motion at a single magnetic pickup.
  Divide each normalized displacement by its frequency ratio, then evaluate
  the flux gradient once. This allows intermodulation: on hard G3, listen
  for the clang around 4.53×, not an extra oscillator at that frequency.
- Per-key tuning (within 2.4 cents; A4 fixed), pickup alignment, hammer
  wear, mounting, spring and damper tolerances are deterministic design
  choices, not measured errors. Voice allocation never rerolls them.
- Fifteen anchor keys set travel, offset, velocity response and two decay
  times. Intermediate keys interpolate the coefficients, not recordings.
  The fit describes one voiced instrument and includes its recorded EQ.
  It does not measure pickup distances or mechanical constants.
- A short key-bed sound accompanies the strike. After note-off, felt
  reaches the tine in about 4–9 ms. Grip, register and residual velocity
  affect the damping. Contact excites a short return sound. The noise is
  deterministic. These are sound-design models, not measured action samples.
- On a same-key restrike in the same voice, part of the tine and bar motion
  survives. Different pitches only inherit a 48-sample transition. CE picks
  idle voices first, so repeats on different voices do not share motion.
- CE calls the part processor on voice zero after summing. The amp applies
  low-end shaping, soft saturation, speaker filtering and one stereo pulse
  per part. It pauses when CE stops calling the part. A stereo-linked soft
  knee above 0.82 protects hot chords. This is not a measured cabinet IR.

Informed by Falaize & Hélie, [Passive simulation of the nonlinear
port-Hamiltonian modeling of a Rhodes Piano](https://doi.org/10.1016/j.jsv.2016.11.008)
and the [1979 Rhodes service manual](https://www.fenderrhodes.com/service-manuals/1979/ch4.html).
See also [Gabrielli et al., analysis of inharmonic overtones](https://doi.org/10.1121/10.0002002).
This is a reduced model, not either paper's full solver.

## Build and compare

From the worktree root, set DEPS to a prepared Tracker checkout with the
CE SDK, GCC Arm 10.3 toolchain and emulator environment.

```sh
make -C tines DEPS=/path/to/Tracker check
```

Outputs: `build/tines/TINES.psyn` and the host performance `build/tines/TINES.wav`.
The test renders notes on the host and exercises the packed ARM image in Unicorn.
This does not establish real-time headroom or device playback.

To render Dry / Trem / Chorus / Tape / Comp / Stack, run `make -C tines audition`
with `V2` set to the saved v2 header directory and `AUDIO_PY` set to a
Python with NumPy and SoundFile. Outputs under `build/tines/audition` use
the same performance with one RMS adjustment per take, not per note.

For the velocity study run `make -C tines piece` with the same `AUDIO_PY`.
`build/tines/night` contains the Night Ferry MIDI score and three 24-bit WAVs.
Stage is dry. Stereo uses chorus and tremolo. Light keeps the same tremolo
but halves the chorus mix and reduces its delay and depth. All three use
one gain based on the dry peak. Every nonzero MIDI velocity is sent
to the voice at least once. The MIDI file carries the notes, not the TINES
settings. The host renderer assigns four parts directly to four voices;
a hardware sequencer can allocate them differently.

Offline calibration uses Python with NumPy and SoundFile. The reference is
[Jeff Learman's jRhodes3d](https://github.com/sfzinstruments/jlearman.jRhodes3d/tree/4508215a0ec6613a2af19d6f4dc7b329e0e7bba0)
(1977 Mark I Stage 73, mono harp recording with EQ; [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
The pinned mono folder has 65 distinct files. The comparison clips trim,
gain-match, fade and arrange excerpts. No recordings are stored in the plugin.

```sh
# MONO = path to jRhodes3d-mono; OLD = saved RC2 tines/ directory
python tines/calibrate.py "$MONO" > build/tines/recomputed.h
diff -u tines/voicing.h build/tines/recomputed.h
clang++ -std=c++20 -O2 -I"$OLD" tines/render.cpp -o build/tines/original
clang++ -std=c++20 -O2 -Itines tines/render.cpp -o build/tines/revised
python tines/fidelity.py "$MONO" build/tines/original build/tines/revised build/compare
```

Use velocity 60 (layer 4) only for evaluation, one example per key.
Other layers use representative velocities 40, 80, 100 and 120 where available.
These are not measured strike speeds. Measure H2 and H3 relative to H1 in a
Hann-windowed 50–250 ms interval. Measure decay between 100 ms windows
starting 0.2 and 2 seconds after onset (1 second for the short C7 recordings).
Scores compare dry host voices, not the full amp or a hardware recording.
TINES-Phrase.wav matches RMS per event to compare timbre; TINES-G3.wav
uses one gain per performance to preserve dynamics. Both put RC2 first.
Neither includes reference audio. The tests check decay and specific
attack bands, not a universal improvement in harmonic accuracy or a
listening preference. compare.py retains the earlier v1/v2 calibration gate.
