# STRUNG • Tracker+ / Mini CE

Two plucked instruments in a standalone `.psyn`. No samples, effect plug-ins or external patches needed. The default is **Koto**. Open **Pluck → Instrument** for **Shamisen**. The selector and pick settings take effect on the next strike. Try alternating notes around MIDI 50–69, with step Volume accents. Hold a note and push M3 up a tone, then let it fall back. A note-off damps the string but leaves a little sympathetic tail. Four voices by default and maximum.

| Macro | Gesture |
|---|---|
| M1 Hand | Bipolar. Bridge to midpoint, with a softer pick toward the centre. Listen for the even harmonics disappearing on the next hit. |
| M2 Bachi | More pick noise, harder excitation and a stronger body. |
| M3 Press | Bipolar. Bend a ringing string ±2 semitones around the patch setting. |
| M4 Sawari | Increase the buzzing contact. Set Ring → Sawari to zero for the cleanest baseline. |
| M5 Humanize | Bipolar. Centre: tight chords. Right: roll from low to high. Left: high to low. Also varies the attack and the weight of each finger. |
| M6 Sustain | Bipolar. From palm-muted short notes to long overlapping tails; changes held decay and note-off damping. |

These are native CE macro assignments, not another layer of knobs. **Pluck** sets instrument, position (0% near the bridge, 100% midpoint), hardness and pick noise. **Pitch** has live Finger press (±4 st), velocity-sensitive Start bend (±7 st) and Settle time. **Ring** contains Sawari, Other strings, Detune and Body. **Size** sets string gauge, body scale and their balance. **Amp** sets the three decay times, Release and Volume. Strike velocity affects level and excitation directly. MIDI pitch bend is separate. For an exaggerated sound, combine a negative Start bend with a slow Settle, high Other strings and a near-bridge strike.

**Pluck → Stroke** changes the excitation. Normal uses the full pick. Alternate switches pick direction on successive strokes of a voice; use Upstroke explicitly for a programmed sequence across multiple voices. Hammer and Pull off make softer, finger-driven attacks with opposite pitch inflections and no skin strike. They are independent note attacks, not legato string fingering. **Pitch → Yuri** adds vibrato after a short delay. Try 20–30% on a sustained note, then ease up M3 for a left-hand press.

**Pluck → Touch** sets how much of the player's hand you hear. Try the same D3 twice, first quietly and then with an accent. The lighter stroke catches the string for longer and sounds rounder. Listen for a short woody tap, a shifting upper harmonic on held notes and a brush as you damp a note. Pick noise controls the amount of contact noise. Touch defaults to 72%; set it to zero to remove the extra hand gestures without silencing the body. Touch follows velocity and stroke direction. It does not spread chord attacks.

**Ring → Body** sets the amount of bridge colour and shared resonance. Try 45% (default) and then 75% on a short D3. Turn Other strings down to hear how the body rings after you damp the note. With Body at zero you still hear the direct string and pick.

### Chords and space

Enter D3–A3–D4–A4 together. Start **M5 Humanize** at the centre, then turn halfway right and repeat. Turn left for an answering stroke. It uses the new **Play → Humanize** control. M5 replaces Choir in the six default assignments; Other strings, Detune and Choir decay are still editable. Humanize and Room start off.

Notes arriving before the next audio block on the same instrument form one chord. The first note starts immediately. At half travel a four-note chord spreads over about 46 ms, at full travel about 156 ms. Inner notes get a lighter stroke, with small variations in timing, velocity and pluck position. A single note gets the touch variation without a timing delay. Set the macro before the chord: it does not reorder ringing notes. A note-off before a delayed strike cancels it, so use longer gates for wide rolls. The Shamisen model allows four-note voicings for performance, beyond the three physical strings.

**Play → Room** blends in a short stereo space after the strings and soundbox. Try 25–40% for a sense of distance. At zero the room is bypassed; use that setting for a dry signal or the Tracker reverb send. The delay network is separate from Ring → Body and does not feed the strings. A stereo-linked soft limiter after the room rounds peaks above 80% of full scale when several attacks coincide.

### String vibration and damping

On either instrument, hold A3 and open **String**. Turn **Vibration** up and listen to the changing weight of the note. The same pluck starts two directions of motion with slightly different frequencies and losses. They reinforce and cancel one another as they drive the bridge. **Beat rate** sets their frequency difference from 0.5 to 8 Hz, capped at 3% of the played frequency in the bass. Vibration defaults to 8% and Beat rate to 2 Hz. Vibration at zero removes this extra motion, not the original vibrating string. For an intentional finger vibrato, use Pitch → Yuri instead.

**Damping** starts at zero. Raise it while the note rings, or set it before the stroke for a muted pluck. This removes energy from the string on every round trip. Letting go of the damper cannot bring back a spent note. **Mute point** moves the contact from 5% of the sounding length near the bridge to 50% at the middle. With light pressure, a partial survives best when its node falls under the finger. Try 25% Damping and move the point between a third and a half of the length. Full pressure stops even those partials. Mute point has no effect with Damping at zero.

Decay still sets the natural loss and Release sets how quickly the string stops after note-off. Damping works with the gate held open. The body, other strings and room keep their own tails.

### Modulation: start with the destination

Open **Str → ~1Damping < Lfo 1** and set it to +20%. In **Lfo**, set 1 Wave to Triangle, 1 Polarity to Uni and 1 Sync to 8 stp. Now set **Str → ^2Vibratn < Env 2** to +60%. Hold a note. The vibration is strongest just after the pick, while the triangle gradually brings the hand down. A damper removes energy: use **Amp → LFO 1 > Level** instead for a tremolo that can open again.

Every destination has four signed depths: **Env 1**, **Env 2**, **Lfo 1** and **Lfo 2**. They add together. Zero disconnects a source and a negative amount reverses it. All 64 depths start at zero. The first 32 patch IDs and the six user macros retain their V9 meanings. The former **Mod** rows are at the bottom of **Play** so both new pages and CE's M7 Velocity tile fit the grid.

| Page | Destinations | When they act |
|---|---|---|
| String | Vibration, Beat rate, Damping, Mute point | While ringing. Raise Vibration to hear Beat rate, or Damping to hear Mute point. |
| Pitch | Press, Yuri | While ringing. Press moves up to ±2 semitones. Yuri has a short onset delay. |
| Ring | Sawari | While ringing. |
| Amp | Tail, Brightness, Level, Trigger, Decay | While ringing. Trigger strikes again only while held. |
| Pluck | Position, Hardness, Pick noise | At each strike, including Trigger repeats. |
| Size | String size | At each strike. |

Each string has its own clocks. On a rolled chord they start at the actual attacks. A note-retriggered sine starts at zero, so use a square, a free-running LFO or repeated strikes to hear it move a pick setting. Body size, string/body balance, sympathetic strings and room act on the sum of all voices and aren't per-string destinations.

### Amp, Env and Lfo

- **Pluck** is the default. With all Level depths at zero the physical string sets the loudness contour. **Tail** adds damping to each strike as you turn it down. **Brightness** rolls off treble on the direct and bridge paths. Both default to 100% for the original response.
- **Pluck via Level** appears when you connect any of the four Level depths. The sum opens a low-pass gate, clipped to 0–100%. Use Uni for a full tremolo cycle. A negative-only signal can close the gate completely. Clear all four Level depths to restore Pluck.
- **Mode → Env 1** opens the gate with Env 1 plus any Level modulation. Env 1 Release replaces the normal string release in this mode. For a swell, try AR with 220 ms Attack, 270 ms Release and string Decay at 80%. The amp shapes existing string energy. It cannot sustain an exhausted string.
- **Trigger** plucks the held pitch again when the sum rises to 50% after falling to 25% or less. It samples the current pick settings without restarting the two envelopes or LFOs. Try LFO 1 Square at 2 steps, **LFO 1 > Trigger** +100% and **LFO 2 > Position** +45%. Note-off stops repeats; the body and room can ring on.
- **Env** has two independent ADSR, AD or AR envelopes. AD plays a single attack and decay even after a short tap. Loop repeats the stages while held, skipping the sustain hold. On key-up a looping envelope releases. Parentheses mark stored settings that the selected shape ignores.
- **Lfo** has two independent oscillators: sine, triangle, rising or falling saw, square, and sample & hold (eight values per cycle). Sync offers 24 tempo divisions from 512 steps to a quarter step, or Free for Speed in Hz (0.0625–16 Hz). Eight steps last one second at 120 BPM. Speed appears in parentheses when synced. Warp X changes timing, Warp Y changes the level curve and −7 inverts it. Uni outputs 0–1, Bi outputs −1 to +1. Retrig Note restarts phase on note-on; Free continues on that lane, pausing during sleep. Tempo is available, not song position.

This follows TRASH's destination-first workflow with classic waves and stage envelopes. It doesn't load TRASH patches, wavetable banks or user waves. The physical re-strike clock runs at audio-block resolution (about 2.9 ms).

### Play: extra performance route

**Play** also provides the original independent connection per sounding string. Select a Source, Destination and signed Depth. Off is the default. Rate runs from 0.25 to 16 Hz for the three time-based sources.

| Source | Response |
|---|---|
| Velocity | Strike strength after Humanize, 0 to 1. |
| Key | Zero at MIDI 60, reaching −1 at 36 and +1 at 84. |
| Pluck env | Starts at 1 and falls to about 37% in one cycle of Rate. |
| Sine LFO | Bipolar, starts at zero for each strike. |
| Drift | Smooth motion between independently chosen values. |
| Random | One bipolar value held until the next strike. |

This route can reach the same 16 destinations. Its Level setting preserves the original relative gain control and does not switch Pluck into Pluck via Level. Try **Velocity → Damping** at −45% with Damping set to 45%: quiet notes are muted, accents ring out. Try **Drift → Press** at 5% for a slight pitch wander, **Pluck env → Sawari** at 65% and 8 Hz for a sharp buzzing attack, or **Velocity → Decay** to let accents ring longer. For bipolar motion on a control such as Yuri, raise its base value to leave room on both sides. Rate does not affect Velocity, Key or Random.

Separately, the default CE Pressure mapping adds up to 42% Yuri on sustained notes. This uses CE's poly-aftertouch path; channel aftertouch is ignored by the pinned firmware. Velocity already affects level and pick behaviour even when Source is Off.

### Size and decay

The five new dials default to the centre. **Size → String size** changes the gauge on the next stroke: thin and bright to thick and round. Thin strings release more sharply and keep more high harmonics. Thick strings spread the impact over time and lose treble more quickly. The note stays in tune. **Body size** moves the shell resonances while it rings. At 0.25x they rise two octaves; at 4.00x they drop two octaves. These are relative sizes, not physical dimensions.

**String/body** uses an equal-power crossfade before sympathetic resonance. At 50/50 both paths have comparable levels on the demo phrases. The body is more prominent than in V6. Try 85/15 for the earlier, string-led balance. At String you hear the direct path, including the pick and local bridge colour. At Body you hear only the shared shell feeding the open strings. Turn Other strings down to isolate it. Leave Ring → Body above zero at that end or the shell is muted too.

| Amp control | What rings |
|---|---|
| Decay | Played string while held. M6 Sustain adjusts this and Release. |
| Release | How fast the hand damps the played string after note-off. |
| Body decay | Wood or skin, 0.25x–4.00x its normal decay time. |
| Choir decay | Open strings, 0.25x–4.00x their normal decay time. Raise Ring → Other strings to hear them. |

For a short pluck with a hollow tail, try String size 25%, Body size 1.50x, String/body 35/65, Decay 20%, Release 25%, Body decay 2.00x and Choir decay 0.50x. Reverse the two decay multipliers to leave the open strings hanging instead.

## Unstrung: 16 patches from natural to experimental

The bank uses the 125-control STRUNG V10 engine, type 712. Start with the dry instruments, then try the room and playing variations. The remaining 12 patches progress from slight beating to extreme modulation. **01–02 keep the original bipolar M6 Sustain.** Start in the centre. On 03–16, turn M6 up from zero for a gesture specific to the patch. M1–M5 retain their normal assignments, including Humanize. Start at 120 BPM and hold D3 for a second or two. Some gestures act on the next strike, so play the note again after changing M6.

| # | Koto | # | Shamisen |
|---|---|---|---|
| 01 | **Koto** · Dry, original settings. | 02 | **Shamisen** · Dry, original settings. |
| 03 | **Koto Cedar** · Bloom opens up the room and the sympathetic strings. | 04 | **Shamisen Bachi** · Bite brings the pick closer to the bridge and shortens the ring. |
| 05 | **Hairline** · Split the pitch into beating strands. | 06 | **Moth Wing** · Swarm speeds up a flutter of sawari. |
| 07 | **Ghost Frets** · Slide a light mute off the octave node. | 08 | **Loose Change** · Scatter separates a second, thinner strike from the first. |
| 09 | **Backwards Rain** · Undertow reverses the pitch sweep inside a swell. | 10 | **Tin Throat** · Choke a buzzing vowel into a fast pulse. |
| 11 | **Tide Clock** · Riptide reverses the rake against a three-step rhythm. | 12 | **Bad Splice** · Dropout adds random gaps and pitch jumps. |
| 13 | **Sunken Bell** · Surface brings the wire out of a huge cavity. | 14 | **Rubber Teeth** · Snap reverses the start bend on a ratcheting string. |
| 15 | **Bird Relay** · Flock shortens the envelope that re-plucks the wire. | 16 | **Fault Line** · Rupture tears a bright attack out of a bass drum sound. |

```sh
make -C strung DEPS=/absolute/path/to/Tracker bank
make -C strung DEPS=/absolute/path/to/Tracker bank-audio
```

`bank` writes `build/strung/unstrung/Unstrung.zip` with native `.patch` files and a control guide. No engine or samples are bundled. Back up your card first. Merge only those 16 files into `System/Synths/Patches/STRUNG/Presets/` under the active system root. In the STRUNG patch browser, open **Presets**. Keep personal sounds outside that subfolder. Do not replace the whole System folder or overwrite a personal patch. Do not load these into a pre-matrix STRUNG engine just because it shares the type ID.

`bank-audio` reads back the archive, plays each patch through the ARM emulator and checks M6 at neutral, halfway to maximum and maximum. `Unstrung.wav` plays all 16 as saved, two seconds each. The four stereo comparisons cover 01–04 (`Natural.wav`), 05–08 (`Hairline.wav`), 09–12 (`Mirage.wav`) and 13–16 (`Rupture.wav`). Listen at 0, 4, 8 and 12 seconds. Each patch plays the same D3 and A3–D4 pair twice, first at neutral then at full M6. RMS matching is for audition only. Settings, including the full-travel changes in editor units, live in `unstrung.py`.

## Build and check

From the repository root, point `DEPS` at an existing prepared Tracker checkout with `third_party/tracker-ce` (tested at `24e7d40`), GNU Arm Embedded 10.3-2021.10 and `.venv` including Unicorn. The standalone makefile reads the SDK flags and reuses the repo WAV writer and loader harness. It does not build SKAN or change dependencies.

```sh
make -C strung DEPS=/absolute/path/to/Tracker check
```

`all` builds only `build/strung/STRUNG.psyn`. `host` runs ASan/UBSan checks and writes `build/strung/STRUNG.wav` (stereo, 44.1 kHz; Koto at 0 s, Shamisen at ~3.73 s, bent Koto with strong sympathetic strings at ~7.47 s). The WAV uses the same model on the host, **not a device recording**. `smoke` loads the packed ARM binary in Unicorn and checks its identity, editor, macro destinations via replayed CE final values, output, release, reset and four simultaneous voices. `check` runs both. Type 712 is provisional: clear of the pinned factory images and patches, not reserved against third-party installs. No physical device, CPU deadline, live screen or card check is implied.

## Model and scope

`waveguide.h` starts with the two slopes of a plucked string. A fractional delay loop lets the waves return to the bridge, losing high frequencies and spreading out in time on each pass. Changing its length bends a sounding note. `engine.h` models two slightly split transverse modes. Their combined motion drives the direct signal, the bridge and the sawari contact. For damping, a pair of delay taps samples the returning wave on either side of the reflection time. Changing their spacing moves the finger. Broader loss at high pressure approximates the width of a palm. Repeated strokes vary in position, bend, pick angle (via hardness) and noise. An explicit reset restarts the same sequence on each voice.

- **Koto:** a short nail scrape, a long wooden body and thirteen open resonances in D hira-jōshi. Try D3, G3, A3, B♭3, D4, E♭4, G4, A4, B♭4 with a delayed press on A3.
- **Shamisen:** the bachi lands on the skin just after the pluck. The smaller body radiates less bass. The low string and its third partial influence when the string contacts the sawari lip. Try repeating D3, G3 and D4 (honchōshi) with alternating light and hard strokes.

Each voice has five short bridge modes. The voice renderer uses the two channels as internal buses: direct sound and bridge force. CE sums each bus across voices. The post-processor on voice zero turns those sums into stereo audio. Always call it, even for a single voice. The force bus drives nine shared body modes before the bass cut in the direct path can remove the cavity response. The pluck and the bachi landing load the body separately. Its sound feeds the sympathetic strings along with the direct sound. The shell and open strings ring across voice steals; changing instruments or resetting clears both. This is one-way coupling, not room reverb or a feedback path into the vibrating string.

The open strings stay at their tuning when you press a note or change keys. The top and bottom strings of the shamisen use different damping and dispersion; register is a proxy for which string the player stopped. Contact excites a short rasp and removes energy from the returning wave. At extreme high pitches the travelling wave fades out in favour of the secondary vibration.

This is an original reduced model, not a port or measured replica. Coaldrake, *Measurement and modelling of the Japanese koto* (ICA 2019, p. 7552) motivates the 84 Hz cavity and 99 Hz structural resonances. Taguti & Tohnai, *Acoustical analysis on the sawari tone of Chikuzen biwa* (2001, p. 199), describes the shamisen's first-string contact but measures **biwa**; the repeated contact and sustained upper partials are qualitative targets.

### Calibration and auditions

Two performance recordings informed the voicing. Neither is a dry multisample set or an impulse response. No recording is included in the synth, the tests or the demo WAVs.

- Torsodog, [Koto performance](https://commons.wikimedia.org/wiki/File:Koto_performance.ogg), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). A 13-string koto performance.
- RutgerMuller, [Japan_Shamisen_Amateur_Improv](https://freesound.org/people/RutgerMuller/sounds/365262/), [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The early strums from the HQ Ogg preview, not a master player or isolated single notes.

`calibrate.py` takes 250 ms windows at eight onsets per recording. It compares median early and late spectral energy across four bands, the attack-to-tail change and coarse peak timing with approximate pitches played on the packed ARM plugin. The last two events form a same-recording cross-check. These are performance-level comparisons, not proof of a physical body mode, the player's exact fingering, or perceived authenticity. The repeated spectral peaks guide the placement of broad body resonances. Both the room and recording chain can colour the result.

```sh
# Run from the repo root with the prepared Python environment. Optional: ffmpeg for calibration only.
PYTHONPATH=tools python -B strung/calibrate.py koto.ogg shamisen.ogg build/strung/STRUNG.psyn
PYTHONPATH=tools python -B strung/audition.py build/strung/gestures.wav build/strung/STRUNG.psyn
PYTHONPATH=tools python -B strung/audition.py build/strung/compare.wav previous.psyn build/strung/STRUNG.psyn
PYTHONPATH=tools python -B strung/audition.py --phrasing build/strung/playing.wav build/strung/STRUNG.psyn
PYTHONPATH=tools python -B strung/audition.py --phrasing build/strung/body-compare.wav previous.psyn build/strung/STRUNG.psyn
PYTHONPATH=tools python -B strung/audition.py --body-only build/strung/body-only.wav build/strung/STRUNG.psyn
PYTHONPATH=tools python -B strung/chords.py build/strung/STRUNG.psyn build/strung/chord-audition
```

`chords.py` plays the same four chords with equal input velocities and no offset between notes. It writes one file per instrument: tight/dry, M5 moving between chords/dry, the same M5 moves with Room at 58%, then the same performance with modulation. The last Koto take uses Drift → Press at 16%; the last Shamisen take uses Pluck env → Sawari at 64%. The harness replays macro-adjusted parameter values, not hardware knob input.

The single-engine audition uses the new stroke and vibrato controls. The two-engine audition gives both versions the same note and pressure sequence and matches RMS, not perceived loudness. Both include CE's shared post-process.

Use `--phrasing` to compare two performances on one engine. Each pair plays the same pitches in the same total time, first with the original gestures and then with changes to timing, velocity, gate length and pluck position. Listen for the Koto bass damping before the press, the accelerating rake and the gaps between Shamisen upstrokes and accents. These are programmed performance choices in the audition, not automatic changes to the timing of Tracker notes.

With two images, `--phrasing` compares the engines using the same rephrased performance. `--body-only` is a diagnostic for the new two-bus engine only: it mutes the direct sound and open strings, then scales the remaining shell response for listening. It is louder than the body in the full mix.

For the earlier V2 → V3 comparison (before Touch), from ARM build `05416b6c` to `edac7025`, I used [the original Koto Ogg](https://upload.wikimedia.org/wikipedia/commons/2/2e/Koto_performance.ogg) and [the first 2 MiB of the Shamisen HQ preview](https://cdn.freesound.org/previews/365/365262_179538-hq.ogg). Average absolute difference in relative band levels (dB, lower is closer) over 0–93 and 120–213 ms:

| Instrument | First six excerpts | Last two excerpts |
|---|---:|---:|
| Koto | 10.78 → 1.31 | 10.08 → 1.72 |
| Shamisen | 7.76 → 3.87 | 8.62 → 6.16 |

The last two excerpts come from the same performances and were inspected during development, not independent validation. The synthesis still reaches peak energy earlier, notably on the shamisen strum (5 ms vs 20 ms for the first group). The recording contains playing and recording conditions that the simple synthetic chord cannot reproduce.

Keep the current positional parameter IDs and model indices stable. Add future plucked profiles to `models` with matching selector metadata. Shakuhachi needs wind excitation and bore modes, taiko needs impact and membrane modes, and kokyu needs a bowed source; implement these as separate voice strategies behind the same CE adapter, not as relabelled plucks. The standalone BOW project is separate. Hardware qualification remains outstanding.
