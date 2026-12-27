# B3K — upper manual and rotary cabinet

A sample-free Tracker+ CE prototype for four simultaneous notes. The default is `888000000` with soft, fast third-harmonic percussion, C3 chorus, light drive and slow rotation. Each part shares one generator clock, percussion envelope, scanner, amplifier and stereo cabinet.

## Console character

Choose **Voice → Console**. Try `888000000`, percussion and scanner off, Direct, Drive zero, and all six macros at zero. Change consoles between phrases.

- **Studio**: tight pickup calibration, lower crosstalk and less drive.
- **Club** (default): moderate pickup variation, worn contacts and a more assertive amp.
- **Church**: wider pickup variation, more leakage and earlier breakup.

These are repeatable virtual instruments, not captures of three organs. The pitch ratios and foldback stay identical. The same wheel keeps its level, harmonic balance and two spill paths across keys and strikes, including while the tape clock moves. Folded and overlapping pitches load the same output through parallel resistance wires; the 4.8% incremental impedance ratio is an estimate.

## Playing

| Macro | What it does |
|---|---|
| M1 Speed | Switch between slow and fast. Fast patches reverse the switch. On Direct or Stop factory patches, turn it fully up to engage fast rotation. |
| M2 Swell | Bipolar expression before drive. Pull down to soften the sound. Most patches start fully open. |
| M3 Drive | Drive the console preamp and, when engaged, the rotary cabinet's output stage. |
| M4 Drawbars | Sweep all nine drawbars through four registrations and back to your own settings. |
| M5 Humanize | Spread simultaneous notes and vary each finger's velocity. Key Click remains in Contacts. |
| M6 Leak / Tape Age | Leak increases shaft and neighbouring-wire leakage. Tape Age increases Wow, Flutter and Wear together. |

Start with Jazz Trio, Gospel Swell, Rock Chord, Glass Answer or Bare Eight. All 26 patches are in `presets.py`. To hear only the manual, turn Scanner Mode off, set Drive to zero, Tone to 50% and Cabinet Mode to Direct. Stop brakes both rotors without bypassing the speakers. In Run, changing Speed reverses a ramp from its current speed and position. Inertia sets the ramp duration. Width at zero puts both microphones together.

## Modulation

In **Src**, set the rates, shapes and envelope times. In **Mod**, each of eight slots has a Source, Target and signed Depth. Set **R1 Source** to **Lfo 1**, **R1 Target** to **Drawbars** and **R1 Depth** to **+50%**. Set **Bars → Morph** to 50%. This travels the full sweep without moving M4. The 20 original patches start with all eight slots off. Six more use the matrix.

- **Lfo 1** and **Lfo 2** have independent sine, triangle, rising or falling ramp and square waves. Choose 0.05–12 Hz or a period from four bars to a sixteenth note. Beat periods follow host BPM (four beats per bar). They do not realign to the sequencer playhead.
- **Note Rnd** rolls once per finger. **Chrd Rnd** gives each key pressed in the same audio block the same value. **GlideRnd** glides between values at Drift Rate. Reset repeats the sequence.
- **Velocity** reads the incoming strike before Humanize. **Pressure** uses the CE system macro for poly aftertouch, mapped to Pressure In on all 26 patches. This is not channel aftertouch. Old patches lack that mapping; use a new bank patch as the starting point.
- **Envelope** rises for Attack Mod then falls for Decay Mod. This one-shot is separate from Bloom and Release. It starts when a delayed finger lands for key-level targets. Set attack to zero to open bright and fade.
- LFOs swing both ways. The other sources run from zero to one. Each depth is a fraction of the target range. Off or zero depth adds nothing. Routes sum before limiting, without overwriting knobs or macros.
- Drawbars, click and leakage can differ per key. Spread, Touch and Bloom latch on press, Release on lift. Humanize combines Spread and Touch; Tape Age offsets Wow, Flutter and Wear together. For shared targets (expression, amp, tape and cabinet), the latest strike supplies note values and retriggers the envelope. Pressure uses the highest value among sounding held keys.

**Editor:** Path, Depth and Morph follow the nine drawbars in Bars. Scanner Mode is in Rot. Voice contains Console, Bloom, Release and the host's Voice Sleep switch. This leaves space for Src and Mod alongside all seven visible macro tiles on the 4×4 grid.

### Six modulation patches in the same bank

| Patch | Listen for |
|---|---|
| Prism | Slow, continuous drawbar sweep with drifting stereo width. |
| Chopper | Square-wave eighth-note swells against a falling dotted-quarter drawbar sweep. |
| Frayed | Shared tape pitch and wear wander under a different registration for each chord. |
| Loose Hands | Some chords arrive tight, others roll. Each finger gets its own click. |
| Ember | Bright, driven attacks fade to bass. Pressure brings upper ranks back. |
| Undertow | All eight routes: a swell, moving horn balance, rhythmic expression, drifting pitch and touch. |

## Humanize

M5 starts at zero on every patch. The first note stays on the grid. Notes in the same 128-frame block form a chord. At low settings the remaining fingers land in input order. Above 25% the gaps widen and the fingers can change order. A single note gets touch variation without delay. Variation changes on each strike and repeats after reset.

| M5 | Maximum spread | Maximum velocity offset |
|---|---:|---:|
| 25% | 12 ms | ±6 |
| 50% | 41 ms | ±16 |
| 75% | 104 ms | ±34 |
| 100% | 200 ms | ±60 |

- **Chord Spread** sets the timing range. Try 25–50% on short stabs. For the loosest rolls, hold the chord for more than 200 ms: a finger released before its scheduled start stays silent.
- **Touch** varies incoming velocity within 1–127. It changes the contact timing and individual note level, including percussion. It does not rewrite the pattern or send MIDI.
- The macro raises both settings together. Edit them separately in Contacts if you only want timing or dynamics. Settings latch at note-on, so moving M5 won't change a held chord.
- An older saved patch keeps its M5 Click assignment. To switch it, map unipolar M5 to Chord Spread and Touch, each at +100%.

## Drawbar sweep

Hold a chord on Bare Eight and turn M4 from 0 to 100. At zero you hear the nine manual positions, including any edits. Each quarter turn reaches another registration. Between stops the engine blends the individual drawbar gains, not whole patches. Changing M4 does not restart the notes, percussion, scanner or motors. Percussion still borrows the 1′ contact.

| Path | Try it on | 25 | 50 | 75 | 100 |
|---|---|---|---|---|---|
| Classic | Bare Eight | `808000000` | `888000000` | `888800008` | `888888888` |
| Soul | Jazz Trio | `838000000` | `808600000` | `888600006` | `888888888` |
| Air | Tide | `008004000` | `008600006` | `608040307` | `808808008` |
| Dub | Cut | `808000000` | `008500000` | `638060000` | `888640004` |
| Rock | Rock Chord | `888860006` | `888000008` | `808400000` | `008000000` |
| Bass | Roots | `800000000` | `806000000` | `818600000` | `888500000` |

In Drawbar Sweep, change **Path** to choose another row. **Depth** sets how far each registration moves away from the manual. **Morph** is the parameter M4 controls. Leave its base at zero for the full travel shown above. Use intermediate values for continuous shading or lock 0, 25, 50, 75 and 100 on pattern steps. The manual knobs retain their positions throughout.

All 26 bundled patches map M4 to Morph. An older saved patch retains its own assignments. To update it manually, replace M4's Upper modifiers with one unipolar Morph modifier at +100%.

## Tape and envelope

| Patch | Registration | Character | Bloom / Release |
|---|---|---|---|
| Still | `508400002` | Direct. Start with M6 down, then try 30% and 95% on a held chord. | Off / Off |
| Tide | `508500003` | C1, slow cabinet, gentle pitch drift. Leave a voice free for the previous chord to fade. | 850 ms / 2.4 s |
| Cut | `718530000` | Stopped cabinet, clipped third-harmonic offbeats. Try a dotted-eighth delay send on selected stabs. | Off / 42 ms |
| Roots | `805000000` | Direct bass with mild wear and stable pitch at M6 zero. | 9 ms / 90 ms |

M6 on these patches moves each Tape control from its saved value to maximum. At zero it restores the patch, so use Still to start completely clean. Wow moves slowly (roughly 0.4 Hz, up to 20 cents); Flutter moves faster (roughly 6–10 Hz, up to 4 cents). All wheel positions share one varying clock per part. Changing the depth does not restart the wheels. Wear rounds peaks and rolls off treble before the amplifier. Tape does not alter the scanner rate, motors or note timing.

Bloom sets the rise time at key-down (up to 3 s). Release sets the fade time at key-up (up to 5 s). With Release off the original key-up bounce remains. With a fade enabled the drawbars ring on, but the percussion contact disconnects so the tail cannot join a fresh accent. Releasing a key during Bloom fades from its current level. Tails count toward the four voices and can be stolen. Echo and reverb remain external sends.

## Signal path

The [scanner circuit](https://dafx16.vut.cz/dafxpapers/38-DAFx-16_paper_54-PN.pdf) follows Fig. 1 and Tables 1–2. A trapezoidal solve updates 18 coils and capacitors, six voltage dividers and a 15 kΩ termination. The scanner sweeps nine taps in each direction at 412 rpm. Chorus opens the return switch, inserting 22 kΩ instead of mixing in a fixed fraction of dry audio. The 115 Ω winding loss and makeup gains are estimates. Tests compare complex responses of all 19 nodes with an independent frequency-domain circuit calculation. This checks the implementation, not agreement with a specific instrument.

Percussion bypasses the scanner. The 1′ contact grounds terminal K; a second or third harmonic feeds the shared accent and returns to its drawbar with a small estimated insertion loss. The circuit uses an exponential recharge and decays to cutoff in about 0.42 or 1.8 seconds. Fast has about 50% more initial output (Hammond service manual, pp. 2-37–2-38). The charge time, threshold and level offsets are voicing choices.

The AO-28 approximation uses asymmetric saturation before the [frequency-dependent expression pedal](https://www.hammondtoday.com/2016/03/21/the-hammond-expression-pedal-eq-properties/). Lowering Swell softens treble more than bass. The shared cabinet amp adds a push-pull curve, supply sag and recovery, and low-band transformer saturation. Direct bypasses the output stage and both speakers. Neither amp is a component-level tube simulation.

The [122-style cabinet](https://doi.org/10.1155/2008/849696) splits the signal at 800 Hz. The horn and drum turn in opposite directions. The direct path varies with distance and angle. Mid and high frequencies radiate differently. Rear and baffle reflections, damped shell modes and slight rotor speed ripple are approximations, not measured impulse responses. At 50% inertia, the horn runs at 46/405 rpm and takes 0.9/1.0 s to reach 95% of a speed change. The drum runs at 38/395 rpm and takes 5.5/4.8 s. These are model targets, not measurements of a specific unit. Volume is after the cabinet.

## Audition

From the worktree root, use `make -C b3 check demo tape-demo sweep-demo human-demo mod-demo audition`. The makefile uses the local SDK when available or the prepared parent Tracker checkout in a standard nested worktree. Override with `DEPS=/absolute/path/to/prepared/Tracker` to point to a checkout with `third_party/tracker-ce` at `24e7d401`, the GNU Arm Embedded 10.3 toolchain from `dependencies.sh`, and a `.venv` with Unicorn.

- `test` runs the real CE instrument allocator, manual, scanner and motor checks with ASan and UBSan. The test build uses the actual firmware branches in place of the two clang-tidy stubs. The wiring fixture expands the rank ranges from [Electric Druid's foldback chart](https://electricdruid.net/technical-aspects-of-the-hammond-organ/).
- `verify-arm` exercises the packaged `build/b3/B3K.psyn` under Unicorn. Type 714 is provisional. B3K retains the preview B3 type ID. Do not install both plugins on the same card. The tests check the pinned stock inventory, not third-party plugins on a user card.
- `bank` produces `build/b3/B3K.zip` with only `System/Synths/B3K.psyn` and `System/Synths/Patches/B3K/*.patch`. All 26 patches go directly in that one folder, including the six modulation patches. The 69 parameters plus host Voice Sleep give 70 stored values. CE can accept unrelated types when parameter counts match, so the test checks both 69 and 70. Earlier archives stored a trailing switch at 26 (now Bloom), 31 (now Path; inactive at zero morph), 34 (now Chord Spread), 36 (now LFO 1 Rate; no active routes) or 68 (now Console; 1 selects Club, 0 selects Studio). Both 0 and 1 ms mean Off. An old patch with sleep disabled may need that host switch set again.
- `verify-release` extracts the ZIP, checks each patch with CE nanopb and compares ARM audio after reload. Macro tests apply the firmware's additive modifier math in the harness. They don't test physical controls.
- `character-demo` renders dry 888, C3 plus percussion, and a Swell/Leslie phrase. Put the previous 68-parameter bank in `build/b3/before/B3.zip` to prepend its render. With it present, `B3K-Console.wav` plays Previous, Club, Studio and Church at 0/4/8/12 s. `B3K-Scanner.wav` and `B3K-Cabinet.wav` switch from Previous to Club at 4 and 8 s respectively. Each take gets one RMS-matching attenuation; no external effects.
- `demo` renders stereo WAVs from the ZIP. `B3K-Stages.wav` repeats one phrase at 0/4/8 s: direct, C3 alone, then C3 with drive and rotating speakers. Only this comparison is RMS-matched; the three original renders are saved alongside it. `B3K-Swell.wav` switches to fast at 1.2 s, then back to slow at 7.5 s. `B3K-Bank.wav` plays Brushwork, Glass Answer, Rock Chord and Sunday Air at four-second intervals.
- `mod-demo` renders `B3K-Hold.wav` (Prism, Chopper, Frayed at 0/6/12 s) and `B3K-Hands.wav` (Loose Hands, Ember, Undertow at 0/8/16 s). The first uses one sustained chord per patch. The second varies strike velocity and simulates CE pressure on the top two notes of the final chord. No added effects or normalization.
- `human-demo` writes `B3K-Humanize.wav`: the same Night Train chords and input velocities at 0%, 50%, 75% and 100% M5, four seconds apart. No normalization.
- `sweep-demo` writes `B3K-Drawbars.wav` (one chord, from Bare Eight through Classic and back) and `B3K-Air-Dub.wav` (Tide sweep, then stepped Cut registrations).
- `tape-demo` writes `B3K-Age.wav` (Still, M6 at 0/30/95% in four-second steps, RMS matched), `B3K-Tide.wav` (native envelopes) and `B3K-Cut.wav` (Cut and Roots mixed at fixed gain). No added effects, pitch processing or drums.
- `audition` writes `build/b3/B3K-dry.wav` from the ARM binary, 44.1 kHz, mono, 16-bit. No samples or effects are mixed in. The event script chooses free lanes and advances time through rests; it does not emulate the entire sequencer or its idle scheduling.

| Passage | What to listen for |
|---|---|
| Bare eight | A single 8′ drawbar. Hear the contact edges and the sustained pitch. |
| Jazz | The same phrase with the three left drawbars out. Clipped chords get a fresh third-harmonic attack; overlapping notes share one decay. |
| Second | With only the 1′ drawbar out, percussion borrows its contact. Listen for the second harmonic fading even as notes join, then the attack after release. |
| Held drawbars | Upper ranks enter under a sustained chord, ending on full organ. |
| Foldback | The top 1′ repeats while the manual keeps climbing. |

## Contact and pickup voicing

Key Click sets both switching speed and the strength of a short resonant response to each contact edge. Each spring has a fixed height and stiffness. A shared stroke plus small local variations determine when each closes and how often it bounces (zero to four times). A short strike can miss a spring entirely. The passing wheel voltage excites the response, so pitch, registration, touch and phase all matter. Release has one smaller rebound. The default is 46%; try 65% for more bite. The Click setting does not change a sustained note.

The timing is a synthesis choice informed by [Moro et al.](https://pubmed.ncbi.nlm.nih.gov/29195432/). For scale, compare the first few milliseconds to [Olichite's line-recorded, EQ'd M100](https://freesound.org/people/Olichite/sounds/244711/) and [hammondman's slow rotary notes](https://freesound.org/people/hammondman/packs/18844/). These are not matched dry B-3 recordings. [Phil Wood's B3 multisamples](https://thedigitallifestyle.com/w/download/hammond-b3-samples-for-the-korg-modwave-by-phil-wood/) include rotary motion and several notes start mid-wave; don't fit the contact envelope to those attacks.

The pickup curve approximates trends in [Stefan Vorkoetter's recalibrated M-111 sweep](https://www.stefanv.com/electronics/hammond_tonewheel_capacitors.html) (third recording): more second harmonic in the bass and less output at the top. Its drawbar changes and recording chain make the absolute levels unsuitable as calibration for a bare B-3 generator. No reference audio is included in the synth.

## Controls and limits

Drawbars run left to right in console order, each 0–8. Contacts sets key click and leakage. Percussion selects Off/Second/Third, Normal/Soft and Slow/Fast. Amplifier controls expression and output level. With Touch off, velocity alters the attack timing, not the held level. Use expression for swells. Pitch bend is not mapped.

The note range is MIDI 36–96. Outside it, notes shift by octaves into the manual. The two pre-mix channels are separate manual and percussion buses: the host must call the post callback once on voice zero. The phase clock and motors pause if the host stops scheduling the part. The oscillators follow gear ratios, but contact timing, leakage, pickup bandwidth, levels and decay are starting voicings, not measurements of a particular console.

## Four-note stress check

`make -C b3 stress` runs the ZIP's Rock Chord patch with C3 added. It measures each 128-frame block of a four-note attack, sustain, six macro changes, replacement of all held notes and release. It checks lane ownership, stereo output, silence after release and audio allocations. The two-part pass creates two lanes per part, not two four-lane instruments with idle voices. The test prints a stereo float audio hash per configuration for comparing builds.

The tape attack enables 90 ms Bloom, 72 ms Release and maximum Wow, Flutter and Wear. The last attack adds eight signed modulation routes. CE SDK `24e7d401`, measured before the B3K rename. Only the three plugin name fields changed; all 26 patches are byte-identical in the combined B3K ZIP `a74831edc590951bb51485c7830be3d4c1fc9fb57a462a2fdc47f5b6e654994c`:

| Configuration | Held instructions/block (tape off) | Attack peak (off) | With tape | Tape + matrix |
|---|---:|---:|---:|---:|
| One four-note part | 549,377–550,100 | 790,882 | 814,491 | 826,925 |
| Two two-note parts | 810,948–812,030 | 1,052,814 | 1,079,373 | 1,093,796 |

The largest measured block is the initial strike with tape and all eight routes enabled. Each extra part runs its own scanner and cabinet. These are emulated plugin instruction counts, not hardware cycles. They exclude the host mixer, sequencer, sample tracks and effects.

## Tracker+ qualification (pending)

1. Before installation, check type 714 and patch compatibility against the intended card. Use an approved test card. Record the firmware revision and ZIP hash.
2. Load Rock Chord. Select C3 and four voices. Check the editor, move each macro and return it to zero. Save and reopen the project. Check that the sound, controls and macro assignments survived.
3. Load Undertow, check all eight routes, change BPM and apply MIDI poly aftertouch. Check that pressure on a single key changes its drawbars. Save and reload a negative depth.
4. Loop simultaneous MIDI notes 40/52/59/64, then 43/55/62/67. Alternate overlapping chords with short staccato repeats. Reverse speed mid-ramp, vary drive and sweep M4, and include sample tracks and stock effects.
5. Repeat with the lower two notes on one part and the upper two on another, two voices each. Record the maximum total audio CPU and any dropouts over five minutes per configuration. CE's Config profiler resets on Play or Stop, so read it during playback (see `tracker-ce/docs/memory_map.md`). Target below 80% peak with no dropouts.
