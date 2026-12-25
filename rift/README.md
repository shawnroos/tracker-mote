# RIFT · 0.7 Mono HQ

## Complete presets-only bank · 01–92

`RIFT-92-Presets.zip` puts every sound in `System/Synths/Patches/RIFT/`. It preserves 01–64 and appends the other 28 references in their original order. It contains no engine. Use RIFT 0.7 and back up personal patches before copying.

From the worktree root, build the two inputs and combine them:

```sh
make -C rift DEPS="$HOME/projects/Tracker" mono bank
PYTHONPATH=tools "$HOME/projects/Tracker/.venv/bin/python" -B rift/official.py \
  build/rift/mono/RIFT.psyn "$HOME/projects/Tracker/third_party/tracker-ce"
PYTHONPATH=tools "$HOME/projects/Tracker/.venv/bin/python" -B rift/pack.py \
  build/rift/mono/RIFT-07-64-Patches.zip build/rift/RIFT.zip
```

The complete ZIP is written beside the first input in `build/rift/mono/`.

## Official sound set · 01–64

The official bank includes Performance (01–54), Routes (55–58) and six favourites from the reference bank. The numbers in the review player stay fixed, so existing ratings and links still identify the same sounds.

| Official | Review ID | Sound | Playing cue |
|---|---|---|---|
| 59 | R04 | Wrong Mouth | Hit harder to open the vowel. |
| 60 | R18 | Half Rate | Accent the initial FM burst. |
| 61 | R26 | Rip Tide | Push both scans further apart with velocity. |
| 62 | R29 | Loose Pins | Repeat the same note to hear the attack change. |
| 63 | R30 | Overload | Let the driven ladder filter close over the attack. |
| 64 | R33 | Dictation | Sweep Tone between vowels. |

The six favourites keep their original fixed modulation, macro assignments, velocity and pressure. They use the 0.7 patch layout with all eight extra slots off. They share the same Mono HQ engine as 01–58. The old reference recordings were made on 0.4.

From the worktree root, with the Mono HQ image built:

```sh
PYTHONPATH=tools "$HOME/projects/Tracker/.venv/bin/python" -B rift/official.py \
  build/rift/mono/RIFT.psyn "$HOME/projects/Tracker/third_party/tracker-ce"
```

Choose one archive in `build/rift/mono/`. Back up the existing engine and patches before copying the `System` folder to the card root.

- `RIFT-07-64.zip`: Mono HQ engine, all 64 patches and playing guide.
- `RIFT-07-64-Patches.zip`: all 64 patches for an existing 0.7 engine.
- `RIFT-07-59-64.zip`: only the six additions. Leaves 01–58 and the engine alone.

To check the bank without replacing any downloads, run the same command with `rift/test_bank.py` instead of `rift/official.py`. It builds in a temporary directory and compares the names and patch bytes with the verified 0.7 release, ignoring ZIP timestamps. It also checks macro returns and simulates an archive that fails verification. Refresh the release fingerprints only after reviewing an intentional sound-set change.

## Performance · 01–54

Each sound has six named Tracker macros. Centre M1 and M4–6. Start M2 and M3 at zero. M3 keeps the original gesture. The other five macros move their matching route depths and a second control. Route 3 adds motion at rest. Route 7 changes another route’s depth. Route 8 is free. The original velocity and pressure assignments are unchanged.

With the 0.7 Mono HQ build available, run from the worktree root:

```sh
PYTHONPATH=tools "$HOME/projects/Tracker/.venv/bin/python" -B rift/performance.py \
  build/rift/mono/RIFT.psyn "$HOME/projects/Tracker/third_party/tracker-ce"
```

`build/rift/mono/RIFT-07-Patches.zip` contains only the 54 patches. `RIFT-07-Performance.zip` includes the same patches, the 0.7 engine and a macro guide. Back up patches with matching names before copying. Neither archive includes the 34 reference studies or patches 55–58.

The private listening page compares **Ride** with **Old Ride** on the same engine. Both move all six macros together, at the same note, velocity, tempo and gain. **Rest** leaves the macros at their starting positions. Each named macro plays in isolation. The comparison checked 324 isolated responses on the packed engine, 216 negative throws and 378 single-route removals in the host renderer. These tests detect inactive controls. Use the recordings to judge the sounds.

## Routes · 55–58

Hold a note on **55 Panic** and turn M3. The first LFO speeds up, the second starts bending its rate, the feedback increases, oscillator B wanders out of tune and the next attack bites harder. To sequence the same control, put M3 on Tracker steps. Try 0, 10, 25, 80, 100, 40, 5, 0% on successive eighth notes. The pattern lives on the Tracker, not in the patch.

`make -C rift DEPS="$HOME/projects/Tracker" mono` builds and checks `build/rift/mono/RIFT-07-Mono-HQ.zip`. The archive contains the mono engine and four new patches (55–58). Back up your RIFT engine and patches before replacing them. Keep one `RIFT.psyn` on the card. Use 0.7 or later for the new patches.

## Set up a route

1. Open **Routes**. Set `R1 Source` to `L2`, `R1 Dest` to `L1 Rate` and `R1 Depth` to +25%. Set L1 to 2 Hz and L2 to a slow triangle in **Clocks**. L1 now speeds up and slows down. Give L1 an audible destination such as `L1 > A Scan`.
2. To change the strength of that effect over a note, set R2 to `E1 → Depth 1`. The envelope changes the depth of R1, not the frequency directly. R1 can start at zero and open only on the attack.
3. Assign any route depth, Smooth Hz or free LFO rate to a native macro. A macro can also change several of them together. Sequence the macro with Tracker step FX. Use **Voice → Motion** to scale both the fixed sends and the eight routes, or turn it down to zero to bypass both.

Each slot has a source, destination and signed depth. Off disconnects a slot. The original 91 sends remain under their destinations. The two filter sections now share **Filter** to make room for **Routes**.

- **Sources:** E1, E2, L1, L2, velocity × E1/E2, Rand, Smooth and Velocity. Smooth interpolates between independent random values at 0.05–40 Hz. Smooth Trig = Gate retains the trajectory across legato notes. Note restarts it. Rand remains a separate held value.
- **Destinations:** all 13 original columns, feedback, delay, independent A/B tuning (24 semitones per full-depth route), resonance and drive for either filter, amplitude, each LFO’s rate and level, and depths 1–8. Amp attenuates only. Positive depth follows the shape and negative depth inverts it. For square-wave gating, use ±100% with Motion at 100%.
- **Timing:** rate modulation spans six octaves either way, bounded to 0.05–80 Hz. With a clock division selected it bends the tempo-derived rate. Level modulation can mute or double the LFO. Rate, level and depth targets take effect on the next 32-frame control tick (~0.73 ms), so two slots can modulate one another without recursion. The modulation clock remains at the output rate in HQ.
- **Examples:** 56 Sump sweeps the delay and filter stages. 57 Side Pull bends A and B in opposite directions. 58 Shiver starts with a tempo-locked gate and then bends both LFO rates.
- **Migration:** control IDs 0–164 remain in place. Old patches load with all new slots off. The old host Voice Sleep bit now selects Smooth Trig and has no sonic effect until Smooth is used. CE appends a new Voice Sleep control defaulted to On. Restore Off manually if you used that setting.

### Compatibility checks

The packed Mono HQ comparison replayed 88 archived patches on 0.6 and 0.7. Each 20-block clip included note-on, combined macro moves and note-off. All clips matched sample for sample. This test is sensitive to rounding: fusing the feedback multiply and phase addition changed 41 clips, so the ARM loop keeps the original rounding boundary. Recheck this when changing the compiler or the oscillator loop.

Across 12 archived cases the median peak instruction count rose 1.4% (maximum increase 3%). The four new patches peaked at 239,488–258,507 instructions per 128 frames including events. The emulator reported 764 bytes of stack, a 240,064-byte peak arena and no playback allocations. These are packed ARM checks, not Tracker timing measurements.

## Rate variants (0.6 comparison)

Raw remains the default build. **Mono HQ** caps the instrument at one note in both the CE header and editor metadata. Output stays stereo, with both oscillators, sub and patch unison intact. Overlapping notes share the same voice. Legato on keeps the envelope running and uses Glide. Legato off retriggers. Chords and independently ringing releases need a polyphonic build.

All 0.7 builds share the same engine name, type ID, 191 controls and patch format. This is **not** a live quality switch. Back up the existing `System/Synths/RIFT.psyn` before replacing it. Do not install multiple copies. No hardware timing claim is implied by the packed tests.

```sh
make -C rift DEPS="$HOME/projects/Tracker" all test    # Raw: build/rift/RIFT.psyn
make -C rift DEPS="$HOME/projects/Tracker" mono        # build/rift/mono/RIFT-07-Mono-HQ.zip
make -C rift DEPS="$HOME/projects/Tracker" hq          # polyphonic HQ: build/rift/hq/RIFT.psyn
make -C rift DEPS="$HOME/projects/Tracker" reference   # host-only 4× tests
```

HQ runs both oscillators, their FX, sync, reciprocal coupling, feedback and the combination operator at 88.2 kHz. Factory mip selection and the maximum phase speed still use the same pitch limits. A 65-tap half-band FIR brings both stereo buses back to 44.1 kHz before the filters. The sub is delayed to match (16 frames, about 0.36 ms). The offline 4× reference cascades two stages for 24 frames of delay. The final limiter, filters, envelopes, drift and LFOs retain their original rates. The reciprocal path still takes one *output* sample and the feedback control still spans 1–64 output samples. Nonlinear feedback trajectories can diverge even with those delays preserved.

Compare identical notes before judging. The private player has 12 patches from three banks. Ride sweeps M3 on Broken Classics and Soundclash, or M1–3 together on Chamber Damage. High +12 holds the same macros up one octave higher. The optional RMS match turns louder takes down in the browser only. The WAVs share one recording gain.

### What the comparison measures

In 0.6, Raw matched the archived 0.5 host output on two renders of all 88 presets and the packed audio on 16 short scenes. The 2× build used 2.19 times the Raw peak instruction count in the median of 12 single-voice comparisons. Four simultaneous Split Desk voices peaked at 1,313,353 instructions per 128-frame block versus 630,077 Raw. These are Unicorn block counts, **not** device timings or CPU percentages. They include note, parameter and voice callbacks in the measured blocks, not other instruments or firmware work. Keep Raw as the default until measured in live playback.

The periodic sine-table probe tested fundamental bins 31, 67 and 129 of a 2,048-frame transform. Median reductions in non-harmonic power relative to total AC power were 34.6 dB (FM), 17.8 dB (Classic pulse/sync), 13.0 dB (Modern fold) and 6.0 dB (XOR). These are isolated, integer-ratio tests, not scores for the presets. A chaotic patch can produce legitimate non-harmonic content, and 4× is not alias-free.

## Chamber Damage

**Take 2 replaces patches 43–54, not the engine.** Keep your originals if a song uses them. Begin with Scan centred, Bite and Rift at zero. Turn Scan clockwise for a different pattern of harmonics on each instrument. Bite breaks up the sound and lets the piano and plucked tails ring longer. Rift brings the movement forward. Start at low monitor volume.

Try the same sweep on Milk Teeth (accelerating ratchet), Wolf Note (tempo-locked triplets), Split Desk (two bows trading sides) and Split Reed (a lower voice through a moving vowel filter). Each patch stores its own M1–M3 routes. The other macros, velocity and pressure mappings are unchanged.

| Instrument | New table | Patches |
| --- | --- | --- |
| Piano | Hammer · felt to competing tine clusters | 43 Felt Tip, 44 Nine Foot, 45 Loose Tack, 46 Milk Teeth |
| Strings | Bow · wood resonance to a comb of scraping partials | 47 Wolf Note, 48 Red Rosin, 49 Gut Punch, 50 Split Desk |
| Flute | Air · a near-sine to three bands of whistles | 51 Open Hole, 52 Split Reed, 53 Bottle Bank, 54 Fox Call |

**Chamber Damage requires RIFT 0.5.** `make -C rift chamber` builds `build/rift/RIFT-Chamber.zip`. No external samples are needed. Old factory selectors 0–9 and User (10) retain their IDs. Hammer, Bow and Air use IDs 11–13. No controls or modulation destinations were added. Back up your engine and patches first.

## Soundclash · Dubstep at 140 BPM

Six basses and six lead replies. Play the bass on MIDI 41 and answer two octaves up on MIDI 65. Give each sound two beats. Leave the first sixteenth of beat three empty for the snare. M3 changes the motion and oscillator interaction, never the volume setting.

| Bass | Lead | Try this |
| --- | --- | --- |
| 31 Blackout | 37 Air Raid | Leave the slow wobble open. Switch the siren from a glide to alternating octaves. |
| 32 Gargoyle | 38 Lip Curl | Hit the vowel hard, then answer with short yelps. |
| 33 Rust Step | 39 Ricochet | Play clipped metal hits against a diving laser. |
| 34 Ripsaw | 40 Flatline | Let the sixteenths cut across one long screech. |
| 35 Trip Switch | 41 Chopper | Sweep M3 from straight eighths through both rhythms to triplets. |
| 36 Drainpipe | 42 Cold Snap | Follow the wet, uneven pulse with a glass pluck. |

`make -C rift dubstep` builds `build/rift/RIFT-Soundclash.zip`. Soundclash works with 0.4 and 0.5. The previews use note timing and velocity; the pattern isn't stored inside the patches.

## Broken Classics

Six basses and six leads follow Six Families as patches 19–30. Each starts with a familiar sound. Hold a note and sweep M3 Rift from 0 to 100% and back. M3 changes oscillator interaction, pitch or movement, not the volume control. Play harder at halfway to hear the accent.

| Basses · MIDI 38 | Leads · MIDI 62 |
| --- | --- |
| 19 Bootleg · 808 sub | 25 Arc Flash · hard sync |
| 20 Battery Leak · acid | 26 Riot Choir · supersaw |
| 21 Axle Grease · Reese | 27 Dog Whistle · G-funk whistle |
| 22 Thumb War · FM slap | 28 Vacuum Leak · Hoover |
| 23 Lockjaw · dub wobble | 29 Glass Teeth · trance pluck |
| 24 Knock Knock · donk | 30 Cart Crash · 8-bit square |

`make -C rift classics` checks the patch mappings against the packed engine and builds `build/rift/RIFT-Classics.zip`. If RIFT 0.4 is already installed, only the patches are needed.

## Six families

18 new patches, three per family. Tap softly, strike hard, then hold the same key.

| Family | Patches | Listen for |
| --- | --- | --- |
| Rubber | Heel Drag, Slingshot, Flat Tyre | Skids, rebounds and an uneven rolling bass |
| Mouths | Bad Dog, Loose Tooth, Talk Back | A bark, a split whistle and a vowel that answers back |
| Dead Air | Pirate FM, Busy Line, Last Station | A signal coming into focus, cutting out or slipping away |
| Scrap | Bin Lid, Loose Change, Freight Hook | A buckling sheet, scattered coins and a heavy iron knock |
| Swarm | Fruit Fly, Ant Hill, Hive Mind | A single buzz, a cluster of ticks and a crowd pulled into tune |
| Pressure | Floorboard, Hairline, Blowout | A stable low note under a creak, a crack or a sudden burst |

Run `make -C rift themes` to build and check `build/rift/RIFT-Themes.zip`. The archive includes a playing guide and the same 0.4 engine. M3 Rift has its own mapping on each sound. On Bad Dog, Tone shapes the oscillators with both filters bypassed. On Hive Mind, pressure draws the voices together.

The 34 reference patches below remain separate: `make -C rift bank` builds `build/rift/RIFT.zip`. The `check` target tests all five banks. Back up personal patches before copying either bank.

## Reference bank · Filters

Both filters have five additional models. Pick A Filter or B Filter on the Filter page. Cut still accepts all seven modulation sources. The Slope row changes meaning with the model. No new parameter IDs or performance knobs.

| Model | Cut | Res | Slope |
| --- | --- | --- | --- |
| Ladder | Low-pass cutoff | Negative feedback around the saturating cascade | 12 or 24 dB/octave |
| Comb+ | Spacing of the teeth | Positive feedback | Bright or dark feedback path |
| Comb- | Spacing of the teeth | Negative feedback, with the first peak near half the displayed frequency | Bright or dark feedback path |
| Vowel | Blend U → O → A → E → I | Narrows the moving formant bands | Two bands or three |
| Phaser | Centre of the phase sweep | Feedback around the all-pass chain | Two or four notches |

**Listen to 30–34.** Overload, Wire Rack, Hollow Wire, Dictation and Phase Sink use the same two oscillators, movement, velocity routes and level. Only Filter A changes. Serial routing feeds both oscillators through A; B is bypassed. Try a held C2. Turn Tone slowly, then try a faster pressure change. Switch Slope on the two combs to hear the loss of high frequencies in the feedback.

Comb tuning follows Cut, including key tracking. A moving delay bends the pitch of what is already in the buffer. Set Key Track to zero for a fixed frequency. Model and slope switches reset the affected filter, so use Cut for smooth sweeps. Each voice owns two separate stereo comb buffers. Each stores 1,280 frames of signed 16-bit stereo, 10 KiB total per voice. This memory is reserved even in bypass; switching models and triggering notes need no new allocation.

## Expression

Under each of the 13 modulation destinations, **VxE1** and **VxE2** multiply the live envelope by the current note velocity. They add to the ordinary E1/E2 sends. For a light bite on every note and a larger bite on accents, set E1 > A Edge to +10% and VxE1 > A Edge to +60%. Full velocity gives +70% before Motion and clamping. Negative sends invert the movement. The Voice → Velocity knob controls loudness independently.

**Rand** draws one bipolar value per voice, shared by all its destinations. Opposite depths move two controls in opposite directions. The draw stays fixed through the release. Voice → Rand Trig defaults to Note, including legato note changes. Gate keeps the draw across a connected phrase. For continuous random steps, use the Hold LFO instead. Motion scales all seven sources.

Try **27 Snap Jaw** for velocity-scaled folding, **28 Undertow** for delayed reverse coupling and **29 Loose Pins** for both envelopes plus random scatter. Play the same key at the same velocity several times, then change velocity. All three bypass the filters and sub.

**Compatibility:** Use the 0.4 engine for the new filter models. 0.3 patches retain their parameter layout. The first 125 parameter IDs are unchanged. Older patches load with the three new sends at zero. CE stores Voice Sleep after the last parameter, so the old sleep setting now selects Rand Trig (Off → Gate, On → Note). Voice Sleep itself resets to On; reapply Off if needed. Back up earlier files before replacing anything.

A playable noise machine built from two wavetable oscillators for Polyend Tracker+ and Mini Community Edition. The factory bank is built for short, violent changes of timbre: a bass that bites through its own attack, a metal hit with a moving edge, a voice that turns into a ratchet. No external effects or sample packs are required.

## Play by touch

All 34 patches use two modulation envelopes, two LFOs and per-note velocity. The engine is unchanged from 0.2. The patch names are the same, so back up your earlier versions before copying these.

Leave the six knobs at rest and play the same key at velocities 38 and 120. On **22 Maw**, the harder attack folds A, then B answers with more sync. On **25 Splinter**, the phase noise lasts longer. On **11 Clang Skin**, the harder strike extends the ring. Hold **15 Chain Dog** to hear the pulse speed change between strikes.

**Voice → Velocity** sets level sensitivity. The native **Velocity** system macro separately changes timbre. For example, raising `E1 > A Edge` with velocity changes the attack more than the sustained sound. Raising `A Edge` directly changes both. Set Voice → Velocity to zero to hear the timbre response without the velocity gain curve. Motion scales both envelopes and LFOs, not the direct velocity routes.

Each patch has its own destinations in `touch.py`. The base oscillator, mixer, amp and filter settings and M3 overrides live in `bank.py`.

## Wider oscillator ranges

0.2 keeps the same editor and patch layout. **Old patches can sound different.** Shape is unchanged through 25%, Classic and Modern Edge through 20%, both cross depths through ±20%, and feedback through ±6%. The upper ranges now go further inside the oscillators. This is not an output gain change.

- FM: maximum phase deviation rises from 1.5 to 6 cycles. Edge keeps its original tuning.
- Classic: the shortest pulse falls from 4% to about 0.83%. Internal sync goes from 16 to 61 slave cycles per master period.
- Modern: phase warp can run backwards within a cycle. Maximum drive into the waveform fold rises from 10× to 37×.
- XFM can move eight octaves in either direction. Through-zero, phase and scan modulation reach three times the previous depth, for both A and B. Extreme pitch increments still stop at ±0.49 cycles per sample.
- Signed delayed self-feedback reaches 3.44 times its old limit. Start low, particularly with a one-sample delay.

## First five minutes

Hold **13 Fault Line**. Wait for the attack to settle, then turn M3 **Rift** from zero to full and back. B is muted and both filters are bypassed. The two LFOs keep scanning A as the pitched sound breaks up and returns.

Start low with **01 Jaw Trap**. Set the pattern tempo to 120 and try a short hold, then a longer one. Turn **Motion** down to hear the static core. Bring it back and push **Rift** on individual steps. Sweep **Skew** slowly through the centre: B moves in and out of harmonic relationships with A. Try this dry before adding sends. Start at low monitor volume, especially with resonance or custom tables.

**Rift is the instrument.** Put Balance at 0% to hide B. Set Motion, Wet and Feedback to zero, disable Sync, then try B to A at 20% with Cross set to TZFM. Raise A to B slowly until the pitch comes apart. Change B Tune to find the point where the loop locks again. This works even with B inaudible: both signals are tapped *after* their oscillator effects and *before* Balance. Return Cross and Sync to Off and Wet and Feedback to zero to isolate A.

| Macro | What moves |
| --- | --- |
| Scan | A and B positions in opposite directions |
| Bite | A Shape, A Edge and B Shape |
| Rift | Both cross depths, combination wet level and signed feedback |
| Tone | Filter cutoffs in opposite directions |
| Motion | Overall depth of all seven modulation sources |
| Skew | B pitch (±9 semitones), balance and unison spread |

Pressure moves B Scan, B to A and A Drive. All six user macros use the native patch mappings. Bipolar controls have their rest position in the middle. Jumps in table, effect, routing or copy count are hard switches; use continuous macro moves for sweeps.

## Find a sound

| Patch | Try |
| --- | --- |
| 01 Jaw Trap | Short bass stabs. Accent every other hit with Rift. |
| 02 Drill Press | Push Tone against the rapidly switching sync ratio. |
| 03 Wire Bite | Phase-locked FM attack. Change Skew to tune the metal. |
| 04 Wrong Mouth | Scan the two vowel tables in opposite directions. |
| 05 Glass Wasp | High, uneven intervals. Raise Bite on the release. |
| 06 Ratchet | Let the square clock chop the low end; change L1 Clock. |
| 07 Heat Sink | Pitch dive over a sub. Set B to A near zero, then negative. |
| 08 Swarf | Very short noisy edges. Vary note length and pressure. |
| 09 Split Tongue | Left and right answer each other. Hold beyond the first attack. |
| 10 Broken Radar | Triplet pitch ramps. Each strike redistributes the unison. |
| 11 Clang Skin | Decays to silence. Use isolated hits and vary Skew. |
| 12 Chain Saw | Three internal pairs per note. Start with one host voice. |
| 13 Fault Line | M3 alone moves a periodic waveform into mutual phase modulation, XOR and delayed feedback. |
| 14 Low Throat | Hold a low note. Lift M3 to push a moving vowel into a snarl. Scan changes the vowel. |
| 15 Chain Dog | Negative feedback and through-zero modulation. Reduce Motion to soften the pulsing. |
| 16 Cavern | A low rumble under a moving band of feedback. M3 raises the band and tightens its resonance. |
| 17 Hot Mic | Turn M3 slowly. A narrow howl climbs out of the bass. Back it off to leave the low note. |
| 18 Half Rate | FM from a hidden oscillator at half the carrier frequency. M3 deepens the modulation. |
| 19 Torn Pulse | M3 squeezes the waveform and raises the internal sync ratio. |
| 20 Buckle | M3 warps the phase and folds the waveform back on itself. |
| 21 Bite Back | The preceding sample from A shifts A’s own phase. M3 raises that feedback. |
| 22 Maw | Move both tables in opposite directions. M3 warps and folds A while B changes pulse width and internal sync. |

**New reciprocal pairs.** In 23 Rat King (XFM), 24 Kickback (through-zero FM), 25 Splinter (phase) and 26 Rip Tide (table scan), B is silent in the mix. M3 increases both directions of modulation. There is no sub, filter, feedback delay or oscillator FX. Reduce A to B to hear the difference between a one-way modulator and a loop.

**Start with Maw.** The two oscillators do the work. No filter, sub, feedback loop or external processing. The starting point is the oscillator technique in [Polygonia’s Ableton interview](https://www.ableton.com/en/blog/download-the-live-set-of-polygonias-new-track-neon-oracle/), without the resonant filtering or Roar used on the record.

**Oscillator studies (18–21).** Hold the same low key and sweep M3 Rift. Each starts at the same position in Throat, with its own scan and articulation. Both filters are bypassed, B is muted, and the sub and cross paths are off. The first three explore the effect families in [Ableton Wavetable](https://www.ableton.com/en/live-manual/12/live-instrument-reference/#wavetable). The fourth isolates RIFT's own one-sample phase feedback. These are original patches, not recreations of Ableton presets.

**Feedback bank (14–17).** Start at low monitor volume. Each patch has its own saved M3 Rift mapping instead of the default one. M3 pushes the delayed oscillator feedback and changes the interaction or filter settings with it. No microphone or external loop is involved. M3 at zero returns to the factory growl, not to a dry oscillator.

## Nine sections

**Osc A / Osc B.** Select a table, move Scan and choose one FX mode. For FM, Shape is depth and Edge is the internal modulator ratio (¼×, ½×, 1×, 2×, 4× at 0, 25, 50, 75, 100%). Classic maps Shape to pulse asymmetry and Edge to slave cycles per master cycle. Modern maps Shape to phase warp and Edge to wavefolding. Tune includes fractional semitones. Pan applies before filtering.

All thirteen factory tables interpolate through nine frames. Fang and Acid sweep harmonic peaks; Throat moves two bands; Rotor and Fray change phase relationships; Chrome and Shards move narrow partial clusters. Hollow changes the balance of odd/even overtones. Pulse varies duty cycle. Shapes travels from a sine through a saw-like spectrum toward a square-like one. The factory tables fade into lower harmonic limits at higher pitches. Hard sync, FM, cross-scan, folding and raw WAVs can still alias.

**Rift.** Each unison pair has its own feedback loop. B acts on A immediately. A acts on B one sample later. The two signed depths have separate modulation rows.

| Cross | What the other waveform controls |
| --- | --- |
| Off | Neither direction. Sync, Combine and Feedback still work. |
| XFM | Frequency ratio, up to eight octaves either way. |
| TZFM | Signed frequency. A sufficiently negative input stops or reverses the read head. |
| XPM | Phase offset without changing the main phase accumulator. |
| XWT | Position within the other table. Scans reflect at both boundaries. |

**Sync** uses B to interrupt A. Hard resets on B's cycle boundary to the phase set by Sync Set. Soft pulls toward zero by the selected fraction. Reverse alternates forward and altered speed on successive cycles: at 50% alternate cycles freeze, at 100% they run backwards. Zero triggers on rising zero crossings of B's actual waveform and resets A to the selected phase. Threshold resets to zero on an upward crossing of the chosen level (−0.9 to +0.9). A change of waveform can introduce several resets in one cycle.

**Combine** replaces a fraction (Wet) of A, leaving B's direct path intact. Mix averages both signals; Ring multiplies them. XOR, AND and OR operate on signed 12-bit waveform values. Min and Max follow the lower or higher wave. Diff rectifies the difference. Compare switches between two levels. Modulo and Fold use B's magnitude to set a moving boundary. Splice passes A when B is positive and B otherwise. Feedback bends A's phase with its own pre-combination waveform from 1–64 samples ago. Each note owns its history. This is a short feedback path, not an echo.

**Mixer.** Balance, sub level, sub tone and octave, then routing. Split sends A and B through separate filters, each with half the sub. Serial runs the sum through A then B. Parallel averages the two filtered mixes.

**Filter (A and B).** The original bypass, low-pass, band-pass, high-pass and notch choices keep their IDs. The new models follow them in the menu. Drive is inactive in bypass. For Ladder it drives the input of the feedback loop. The other models use a saturating input stage when Drive is above zero.

**Unison (in Voice).** Off uses a single pair. Classic detunes copies; Shimmer and Noise change tuning and scan at slow and fast intervals. Phase restarts in sync. Position spreads copies over the tables, Random chooses offsets per strike. Width sets stereo placement. Unison stacks two or three pairs *inside* a host voice. It costs processing time even when Balance hides one oscillator.

**ENVs / Clocks.** Amp has ADSR. E1 and E2 have their own ADSR and a loop switch that repeats attack, decay and release while held. L1 and L2 can run in Hz or beat divisions (T = triplet). Hold picks a random value per cycle. Retrig off retains phase between notes while the voice runs, not transport phase during sleep. Edit signed depths directly under a destination: E1, E2, L1, L2, VxE1, VxE2, Rand. For example E2 > B to A changes how deeply B modulates A in the selected Cross mode.

**Voice.** Volume, Motion, global pitch with up to ±24 semitones of modulation, glide time for overlapping legato notes, legato, velocity sensitivity, filter key tracking and the host Voice Sleep switch. A fully released voice goes quiet; no effect tail is shared across notes.

## User tables

Use the A WAV or B WAV picker on the oscillator page. Choose **User** for that oscillator and set **Frame** to the length of *one cycle*, not the number of cycles. Provide a mono PCM WAV with 2–256 consecutive complete cycles of 128, 256, 512, 1024 or 2048 samples each. Prepare DC-free cycles with matched phase and no duplicated end sample. RIFT ignores filename guesses. A wrong frame length that still divides the file will sound different. Missing, incomplete or out-of-range data falls back to Fang. Files are read as raw cycles, not analyzed or pitch-corrected. The factory bank uses neither WAV slot.

## Build and verify

From this checkout, with the Tracker dependencies installed in `$HOME/projects/Tracker`:

```sh
make -C rift DEPS="$HOME/projects/Tracker" check
```

Uses the existing tools, GNU Arm Embedded 10.3-2021.10, CE SDK 24e7d401, Clang sanitizers and Python with Unicorn. `build/rift/RIFT.zip` contains the native `System/Synths` layout and this guide. Engine ID **717**, two voices by default, four maximum. Check other non-factory IDs for collisions before installation. The build does not touch a card.

The packed tests compare two voices at fixed MIDI velocity while changing the saved velocity mapping on just one voice. The tests also check periodic reads, mip boundaries, modulation, distinct modes, pitch, gate and stereo behavior, native metadata, patch round trips and packed ARM callbacks. Instruction counts include the defined probe's MIDI, live edits, activity and rendering; there is no shared post callback. Counts do not include cache stalls, other synths or host processing. They are not hardware timing. Check matched live patterns with the actual peer engines and card hashes before deciding polyphony. Offline export bypasses the real-time guard.
