# BOW — bowed strings for Tracker+ / Mini CE

For an exposed cello, open **Player → Instrument → Cello**, and hold D2 (MIDI 38) for four seconds. The bow changes direction without restarting the note. Connect F2 and A2 on the same voice, then play two short D3 notes. Compare **Dolce** with **Martele** at the same velocity. Two voices by default, four maximum. No samples required.

## Performance bank

`BOW-Performance.zip` includes the BOW plugin, twenty patches and `Performance.txt`. Back up the card first. In the existing `System/Synths` folder (or `.system/Synths` if that is the one on your card), copy the new patches into `Patches/BOW` before the plugin. Preserve personal patches and keep only one BOW plugin with ID 713. The zip does not contain or replace a Tracker project or global configuration.

| Patch | Starting sound | Try together |
| --- | --- | --- |
| 01 Close Cello | Dry, fixed cello | Swell + Wood |
| 02 Felt Bass | Dolce, damped, tape | Grip + Swell |
| 03 Ember Viola | Short accented attack | Bridge + Spread |
| 04 Silk Violin | Soft attack, subtle chorus | Vibrato + Spread |
| 05 Pulse Cello | Detached bow and pulsing level | Grip + Vibrato |
| 06 Wide Arco | Auto instrument, longer release, wide stereo | Wood + Bridge |
| 07 Spool | Slow strings, worn tape and chorus | Swell + Spread |
| 08 Undertow | Quarter-note duck, compressed sustain | Wood + Spread |
| 09 Twin Horn | Driven, fast-spinning upper strings | Grip + Swell |
| 10 Switchback | Eighth-note pumping bass, heavy tape | Grip + Bridge |
| 11 Pizzicato | Open, ringing finger pluck | Grip + Bridge |
| 12 Pizz Mute | Short, damped pluck | Swell + Wood |
| 13 Two Planes | Dry reference: two directions of string motion | Swell + Wood |
| 14 Moth Wing | Slow, unrelated waves move the bow and string | Grip + Vibrato |
| 15 Glass Thread | Finger moves between the halfway and one-third nodes | Bridge + Wood |
| 16 Paper Koto | Bent pluck, then the fingertip lands. Try repeated D3s. | Grip + Bridge |
| 17 Elastic Rail | The contact point moves toward the bridge as the string stiffens | Grip + Swell |
| 18 Breathing Box | The cavity grows as the bow slows, then shrinks again | Swell + Wood |
| 19 Fault Loom | Random contact points over two- and three-step pulses | Grip + Bridge |
| 20 Octave Mill | Octave shifts pull the stiffness and body size down | Swell + Bridge |

Every patch contains all six macro routes. Tracker stores the **pad columns separately**. On Tracker+, use a new project or copy, choose **Config → Project → Performance presets → Per Project**, then follow `Performance.txt` to set six free columns. Its values are Performance offsets, not absolute macro or MIDI values. The first row resets each column. A pattern command can change the starting point under the pads.

## Play

| Native page | MIDI CC | Controls, in order |
| --- | --- | --- |
| Bow | 20–23 | **Pressure** widens the grip region. **Speed** controls travel, brightness and level. **Position** moves from bridge toward fingerboard. **Rosin** adds hair texture, including the rub of a finger shift. |
| Stroke | 24–27, 90 | **Pitch** offsets the note by up to ±12 semitones. **Attack** (3–850 ms) and **Release** (25 ms–2.5 s) set base times. Bowing, instrument and velocity shape them. **Vibrato** grows after onset on stopped notes. **Vib Rate** sets the base rate before the player's small fluctuations. |
| Voice | 28–31 | **Size** lengthens the internal air paths and lowers body resonances as the instrument grows. **Body** blends the pickup with radiated sound. At zero you still hear the effect of the bridge on the string. **Damping** softens the string and increases loss. **Volume** sets output before limiting. CE adds Voice Sleep. |
| Player | 80–83, 89 | **Instrument**, **String**, **Bowing** select the player setup at note-on. **Sympathy** mixes the other strings. **Variation** sets how differently each note speaks. |
| FX | 85–88 | **Width** expands the natural stereo image from 100% to 300%. **Chorus** adds two moving short delays to the sides. **Tape** softens the highs and saturates peaks. **Tremolo** pulses the level at Vib Rate. |
| Motion | 14–18 | **Division**, **Pump**, **Comp**, **Wear**, **Rotor**. The first six patches leave these effects off. |
| Strings | 91–95 | **Stiffness**, **Flex**, **Tilt**, **Finger** and **Point**. |
| ENVs | — | Two independent modulation envelopes. |
| LFOs | — | Two tempo-synced or free oscillators. |

### Modulate the instrument

Start on **13 Two Planes**. Hold D3. Open **Strings** and turn **LFO 1 > Stiffness** to +30%, then **LFO 1 > Flex** to −35%. The string stiffens as the bridge becomes less flexible. Try **Bow → LFO 2 > Position** at +8% to move the bow against that change. At 120 BPM the two sweeps take one and two seconds.

Each destination has four signed rows directly below it. Zero disconnects a source. Depths add to the macro-adjusted base before clamping and smoothing. Full depth covers the control range, except Pitch where 100% moves an octave. The 17 destinations are Pressure, Speed, Position, Rosin, Vibrato, Vib Rate, Pitch, Size, Body, Damping, Volume, Sympathy and all five Strings controls. The six Performance macros still work independently. Neither envelope is connected to volume by default.

- **Stiffness** lets upper partials travel faster and adjusts grip on light, hard and near-bridge strokes. **Flex** controls the bridge delay on the second axis. **Tilt** couples that motion to the wood. Use Flex and Tilt together. Patches 01–12 leave these at zero for the original sound.
- **Finger** increases the damping from an additional fingertip. **Point** moves it from 5% to 50% of the speaking length. With Finger low, harmonics with nodes near Point ring longer. Heavy pressure shortens all of them. Point needs contact. For pizzicato, the finger samples Position, Speed and Pressure at the start of the pluck. Modulate the string, body and finger to reshape the ringing tail.
- **ENVs**: ADSR, AD or AR use the stage times. Loop repeats while held. One-shot AD continues after key-up. Alternatively select Sine, Triangle, Saw Up, Saw Down, Square or Sample & Hold. Rate = Free uses Duration for wave envelopes. Without Loop a wave holds its endpoint until key-up. Each source stops with the voice, so use enough Stroke Release to hear its tail.
- **LFOs**: the six waves above, unipolar or bipolar. Sample & Hold picks eight values per cycle. Rate = Free uses Hz. Retrig = Note restarts each fresh stroke; Free preserves phase between strokes but pauses when the voice sleeps. Slurs continue all four sources. Synced cycles run from 512 steps to half a step. One step lasts 15/BPM seconds. This follows tempo, not song position.

Patches 13–20 have neutral inserts at rest. Try a sustained note on 14, 15 and 17–20. Fast Pitch and Position changes can deliberately produce sliding, rough or unstable notes.

### Electronic playing

- Hold a chord for two bars on **08 Undertow**. **Pump** dips the level on the beat and lets the strings swell back. Set **Division** to quarter, eighth, sixteenth, dotted eighth or eighth-note triplets. It follows Tracker BPM, not a kick input. Start notes together on the beat: each fresh stroke starts its own cycle. Slurs and tempo changes keep its phase. The plugin cannot see song position.
- Try **Comp** on a short bass figure. It links left and right within one voice, brings up quieter strokes and controls loud peaks. It does not compress the whole chord as a bus.
- On **07 Spool**, turn **Wear** down to hear the difference between tape speed drift and the saturation on the FX page. Wear combines slow wow, faster flutter and high-frequency loss. It intentionally bends pitch. Set it to zero for steady tuning.
- Hold an upper note on **09 Twin Horn** and move **Rotor** from 30% to 90%. The top spins faster and wider than the low end. The speed takes a moment to catch up. Use headphones or stereo monitors.

Motion follows the FX page. Both pages start neutral on a fresh patch. Use Tracker sends for delay and reverb.

### Instrument and articulation

**Instrument.** Choose a fixed instrument to keep its body throughout a melody. Auto selects a body at each new stroke and keeps it throughout a slur. The string numbers run from IV (lowest) to I (highest).

| Instrument | Auto selects on MIDI | IV | III | II | I |
| --- | --- | --- | --- | --- | --- |
| Bass | below 36 | E1 | A1 | D2 | G2 |
| Cello | 36–54 | C2 | G2 | D3 | A3 |
| Viola | 55–61 | C3 | G3 | D4 | A4 |
| Violin | 62 and above | G3 | D4 | A4 | E5 |

**String.** Auto selects the highest suitable open string. Open strings have no finger vibrato. For a darker, vibrating violin A4 use III instead of II. You can also select a string above the requested note for deliberately unphysical colors. Play in MIDI 28–88 for the tested Auto range. Pitch is bounded at MIDI 18–100. Pressure and position extremes can skate, break up or speak on other harmonics.

**Bowing.** Natural balances a soft catch with a sustained note. Dolce takes longer to speak and lets the note ring. Martele digs in with a short, accented attack. Detache starts a fresh stroke even on overlapping notes and damps the release sooner. Leaving Detache also starts a fresh stroke. Natural, Dolce and Martele slur different pitches when they overlap on the same voice. A slur keeps the bow moving but uses the new articulation for the rest of the stroke, including release. A repeated pitch always gets a new stroke. Use one voice to keep a line connected. Very short gates can close before low notes speak.

**Pizzicato.** Set **Player → Bowing** to **Pizzicato** or **Pizz Mute** on any instrument. Each note gets a fresh pluck, even when notes overlap. Hold D3 and let it ring. Pizz Mute rests a finger a quarter of the way along the string: some harmonics ring longer than others. Both styles die away even while held. Note-off adds the usual Release damping. A pluck replaces the previous stroke on that voice. Releasing a later key cannot restart a finished pluck.

**Playing the pluck.** Speed sets how far the finger pulls. Pressure and velocity sharpen the release. Position moves the finger from near the bridge to halfway along the string. Attack softens the fingertip rather than delaying the note, and Rosin controls a brief brush at release. Damping changes how long the string rings, including on held notes. Body keeps some direct string sound at its maximum. Try Bridge and Grip between notes. The six macros and parameter indices are unchanged. Saved Bowing values 0–3 retain their meanings; new values are 4 and 5. Recheck external MIDI CC 82 automation because its full range now covers six choices.

**Variation.** Repeat D2 at the same step volume. At 100% (default) each stroke has its own catch, contact point and bow weight. The contact point settles toward Position as the note speaks. On stopped notes, finger vibrato also varies in depth, rate and how quickly it develops. Slurs change the finger motion without starting a new stroke. Each voice follows its own repeatable sequence, even through silence. A full voice reset restarts it. The sequencer still sets the timing, note and velocity. Try 40% for a tighter ostinato or 0% for the earlier v7 response, which still includes the original hand drift and rosin noise.

## Performing on Tracker

Start on a fresh patch. Hold a cello D2. On the **Macros** screen, move **Swell** from −45 to +30 over two seconds. Bring **Spread** up to 90, add **Vibrato** at 45, then ease Swell back. This works without retriggering the bow. For live pads, assign **S1 macro 2** and **S1 macro 4** in Performance mode (use the matching synth slot). For a pattern, use the synth track’s A–F CC effects. Pitch bend stays at ±2 semitones.

| Macro | Pattern / MIDI CC | Turn down | Turn up |
| --- | --- | --- | --- |
| 1 Grip | A / 102 | Lighter contact, less hair noise | More pressure, rosin and tape saturation |
| 2 Swell | B / 103 | Slower, quieter, more damped | Faster bow and more level, less damping |
| 3 Bridge | C / 104 | Softer fingerboard sound | Move toward the bridge, brighten the string and expose the hair |
| 4 Spread | D / 105 | Natural stereo | Widen and gradually introduce chorus |
| 5 Vibrato | E / 106 | Original playing motion | Deeper, faster finger motion plus a light pulse. Open strings get the pulse only. |
| 6 Wood | F / 107 | Smaller body, closer pickup | Larger cavity, more body and sympathetic ring |

Grip, Swell, Bridge and Wood show −63…+63 on the macro screen (raw 0…126, centre 63). Spread and Vibrato show 0…127 and start at zero. The macros offset the patch controls, so you can dial in a starting tone on the FX page. Width and Chorus add opposite signals to left and right. Folding to mono removes the widening, leaving the centre intact. Tape and Tremolo affect both channels. Motion controls are independent of the six default macros.

## Playing dynamics

Try a row of separated notes at step volumes **19, 38, 60, 80, 100**. CE maps the sequencer's 0–100 step volume to note-on velocity (0–127). BOW treats zero as a lift. For nonzero notes the step changes bow speed on a curved response, and separately changes the friction threshold. Light contact takes longer to catch. At the upper end the player leans into the string, then eases off as the note settles. Dolce reduces this accent. The Pressure and Speed knobs still set the baseline; the master Volume is independent.

A slur changes the target bow weight without restarting the attack. The wrist follows the new velocity over several blocks. To swell on one held note, automate Swell or Speed instead of sending another note. `velocity.wav` plays five isolated strokes at MIDI velocities 24, 48, 76, 102 and 127 on cello D2, then violin A4. It resets the voice between strokes to keep everything except velocity identical.

## Model and references

Two delay lines carry velocity waves from the contact point to each end and back. Position splits their total period. The bridge reflection has a symmetric loss filter, with one sample of delay removed from the line. Pressure sets a release threshold for the mismatch between bow and string velocity. The hair must slow below 72% of that threshold to grip again. The two states have different friction curves: the same relative speed can transmit different forces depending on the previous motion. This is a bounded hysteresis approximation inspired by McIntyre, Schumacher & Woodhouse, *On the oscillations of musical instruments* (1983), §§II.C–D, [doi:10.1121/1.390157](https://doi.org/10.1121/1.390157), not an implementation of the entire paper or a port of Soli.

The model integrates bow travel and eases through a reversal near each end. Stopped strings have asymmetric vibrato, interrupted by finger changes. A new stroke on the same body preserves its resonators; a repeated note on the same string also retains the returning waves while the voice is active. Each voice has independent gesture and noise state. A full voice reset restores the initial seed.

Each instrument has 32 body resonances. The lowest six model a moving bridge: five plate modes and an air mode coupled to the first plate. The returning string wave includes the bridge velocity from the previous sample. A short pulse follows the bow's changing load when it first grips, not during slurs. Lifting the bow reduces the force driving the body. The resonances keep their own decay rates until the final fade into voice sleep. Each unplayed string contributes a separate sympathetic mode near a harmonic of its open tuning.

Inside the body, two short paths carry pressure along the instrument and across its lower bout. At the default cello size the round trips take about 4.3 and 2.5 ms. The paths exchange energy at each reflection and lose high frequencies at the walls. Returning pressure moves the first plate and air mode and contributes to the sound through the openings. Each body has its own effective dimensions, output polarity and level compensation. These are approximations of internal reflections, not a room or reverb send.

The 26 radiation-only modes combine a broad ten-band envelope with 16 narrower peaks. Only the low bank feeds back: stereo, hair noise and the radiated mix never enter the bridge return. Frequencies in `wood.h` use peaks from the Neumann and accelerometer responses in [Alex Harker's OctetViolins](https://github.com/AlexHarker/OctetViolins/tree/f4f4c062fe0374a71272ebab252f6ecb5e54b440/resources/IRs) (University of Huddersfield; [license](OctetViolins-LICENSE.txt)). Reference pairs: 08 Contrabass, 06 Baritone, 04 Alto and 03 Mezzo, respectively. These are related instruments, not exact measurements of a conventional cello or violin. Widths, radiation gains and the mechanical coupling are approximations. This is modal synthesis, not playback or convolution.

The broad envelope uses spectral measurements of [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE/tree/440300901dfe9275fd84e0b7763af1f8443ae62e/Strings) (CC0): Solo Contrabass `BKCtbss_SusNV_E0_v3_rr1.wav` and `C1`, Cello Section `susvib_C1_v3_1.wav`, Viola Section `ViolaEns_susvib_C2_v2_1.wav` and `D3`, and Solo Violin `LLVln_ArcoVib_A4_f.wav`. These are tonal references, not measured impulse responses. No recordings are embedded or required.

## Selection and voice ownership

BOW uses CE's C plugin API. `controls.def` declares the saved IDs, ranges, format, CC and modulation slots. `metadata.h` submits fixed editor rows and macros directly to the host. The plugin does not allocate during metadata construction or formatting. CE still allocates its own patch and UI objects. Each voice needs one contiguous slot. If that slot is unavailable, BOW returns null to the loader.

The benchmark emulates plugin callbacks only. It does not reproduce the Tracker's host heap, other engines, Workspace writes, UI or interrupt timing. A previous build crashed on Tracker+ after model selection. Do not treat an emulator pass as hardware clearance.

## Build and check

From the repository root, with the existing CE SDK, GCC Arm 10.3 and Unicorn Python environment:

```sh
make -C bow DEPS=/absolute/path/to/Tracker test demo smoke performance
```

`DEPS` defaults to this checkout. The standalone build reads the repo's DSP utilities, WAV writer, SDK flag extractor and emulator without changing them. All products go in `build/bow/`:

- `all` builds `BOW.psyn`.
- `test` runs native ASan/UBSan checks for pizzicato pitch, decay and articulation changes, Motion timing, tape continuity, stereo compression, same-velocity attack and harmonic variation after silence, repeatable reset, cavity travel time and decay at three sizes, bridge feedback at the dry pickup, body ring-down, friction history, bow changes, player controls, harmonic balance, pitch, sustain, release, reset, pitch bend and control extremes.
- `demo` renders `solo.wav` (dry exposed cello), `bow.wav` (one motif on bass, cello, viola, violin), `registers.wav` (register study) `legato.wav` (connected notes and swells), and `velocity.wav` (touch study).
- `smoke` loads the packed ARM image in Unicorn. It checks selection with limited memory, allocation failure, retriggers and note ownership, metadata, audio, dry bridge response, the four bodies, held-note macro changes, pluck velocity and damping, Pump against two host tempos, mono compatibility, lifecycle and factory identity collisions.
- `python bow/triad.py --assign-only --out build/assignment` exercises selection with zero through four voices. `python bow/triad.py --out build/baseline` records the two- and three-voice workloads. To compare a later build use `python bow/triad.py --out build/candidate --reference build/baseline/summary.json`. Use the Tracker Python environment and a fresh sibling directory each time. Output appears only after validation. Counts are Thumb instructions, not cycles.
- `bank` builds the local ZIP, writes `Patches/BOW` and `Performance.txt`, and renders `bank.wav` in patch order. It checks the wire format, saved routes and parameter ranges before playing each decoded patch through the ARM voice. The pad sweeps approximate Tracker's Performance offsets with neutral macro starting values.
- `performance` renders `performance.wav` with the packed ARM voice. The same notes play dry, then with all six macros automated from 7.40 s. The halves are RMS matched. Both checks replay CE’s additive modifier math from the plugin metadata and send the resulting parameters to the voice. They do not run the Tracker UI, sequencer or hardware clock.

**Provisional Tracker ID 713** is below CE's first effect ID (1000). It avoids consuming a dynamic ID before OXIDE. The first 26 controls keep their indices. A v9/v10 Voice Sleep value becomes LFO 1 Retrig, with no modulation routes active. The new Voice Sleep is at index 126. Voice Sleep from a v8 patch lands on Division, which resolves to 1/4 with Pump off. Voice Sleep from 12- or 16-control patches lands on Instrument or Width, where both 0 and 1 resolve to the neutral setting. On a v7 patch the old Voice Sleep value becomes Variation (Off = 0%, On = 100%). The new Voice Sleep defaults to On. Recheck both settings if you previously disabled sleep. Saved patches can restore their old macro names and assignments. Start from the new defaults to use this map, and check existing patterns: B now rides Swell and D widens instead of changing attack/release. The build cannot check other third-party IDs on your device.
