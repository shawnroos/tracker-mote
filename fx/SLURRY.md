# SLURRY

A stereo Sample Editor effect for Tracker+ and Tracker Mini on Tracker CE. One effect, 13 models and 30 starting sounds. It processes audio, not MIDI. A stack shifts the whole recording, including every note of a chord.

## Install and listen

Back up the card. Merge the contents of `System/Effects` into the card's existing `System/Effects` (or `.system/Effects`). Do not replace the System folder or overwrite personal presets. Leave the names intact:

- `SLURRY.ptfx`
- `Presets/SLURRY/*.ptp`

Use a sample copy. Select a region, choose **Load Effect → SLURRY**, then **Load Preset**. Use **Preview** first, **More** for the next page and **Apply** to print. No synth or other effect is required.

Start with **Shoegaze**, **Glass Sky** and **Suspended** on the same chord. Try **Split Atom**, **Sea Legs** and **Inside Out** to hear the other end of the range. For **Glass Sky** or **Suspended**, include about two seconds of silence after the sound in your selection if you want to hear the full decay. SLURRY never adds time. It can turn a mono sample into stereo, which uses more sample memory.

## Controls

1. **Model / Voices / Amount / Mix** — 2–16 voices including the original centre. Amount changes the character of the selected model. Mix blends the result with the untouched sample. Mix 0 bypasses everything.
2. **Shape / Blend / Width / Stack** — Shape distributes the companions around their pitches. Native chooses a curve for the model. Blend moves the processed sound from the centre to the companions; it is separate from Mix. Width controls the processed stereo image (0 mono, 100 normal, 200 extra wide). Stack assigns notes in order, then doubles them. Use at least three voices for a triad, four for a seventh. Sub gives the lower octave twice the weight in the voice allocation. Deep Sub drops two octaves.
3. **Drift / Spread / Tone / Seed** — Drift controls pitch movement or variation between grains. Spread separates the voices in time. Tone darkens or brightens the companions. Seed chooses a repeatable arrangement of phases, delays and grains, not a new set of knob values. Zero is a valid seed. Save Preset stores all twelve positions.

## Find a sound

| Model | What Amount does | Try |
|---|---|---|
| Classic | Widens a steady detune around the original | Close Double, String Section |
| Super | Pulls the outer voices sharply apart above 60% | Wide Saw, Split Atom, Power Grid |
| Analog | Adds slow tuning errors and faster flutter | Tape Choir, Loose Motor |
| Sync | Shortens the shared pitch reset cycle for a metallic edge | Reset Teeth, Chrome Fifth |
| Hyper | Speeds up and deepens a short modulated delay | Short Circuit, Liquid Metal |
| Ensemble | Takes a gentle chorus into exaggerated pitch bends | Tine Chorus, Sea Legs |
| Shimmer | Raises the level of octave-up fragments and lengthens their wash | Halo, Glass Sky, High Windows |
| Dimension | Separates near and distant copies in stereo | Side Room, Wall To Wall |
| Swarm | Breaks the sound into shorter, wider, sometimes reversed grains | Vocal Dust, Inside Out |
| Cloud | Spreads long grains and brings up a low octave | Low Mist, Suspended, Night Swell |
| Scatter | Shortens and reverses more fragments across a wider time range | Ghost Steps, Paper Cuts |
| Noise | Turns the recording into tiny, rough grains; silence stays silent | Sandpaper, White Out |
| Haze | Softens and blurs slowly drifting copies | Soft Focus, Shoegaze, Faded Major |

The first attack fades into the effect while the delay lines fill. A very short selection may end before a slow model develops. For loops, preview the join: keeping the length does not guarantee a seamless boundary. The effect has no access to tempo, loop markers or samples beyond the selection.
