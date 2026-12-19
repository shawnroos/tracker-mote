# MOTE FX

Four offline Sample Editor effects for Tracker+ and Mini running Tracker CE. Start with a copy of a sample. Select a region, choose **Load Effect → MOTE**, and load one of the four files. Use **More** for the next four controls. **Preview** auditions the result; **Apply** writes it into your sample. Use **Undo** to go back.

## Find a starting point

Each effect has 16 presets. Load the effect first, then use **Load Preset**. Try these pairs on the same selection.

| Source | Start here | Go further |
|---|---|---|
| Granular · vocal | Double Linen adds a second voice | Choir Melt drifts up a minor third |
| Granular · bass | Bass Bloom adds a lower octave | Slow Avalanche reverses low grains |
| Granular · keys | Fifth Veil adds a fifth | Glass Rain scatters a reversed fourth |
| Granular · chords | Soft Focus blurs the attack | Tape Confetti breaks up the harmony |
| Granular · hats | Brushwork thickens the texture | Moth Wings turns hits into a buzz |
| Granular · strings | High Strings adds an octave | Fireflies spreads short bright grains |
| Slicer · break | Pocket Fill adds occasional doubles | Six Pack rolls six hits per step |
| Slicer · percussion | Triplet Skip leaves gaps | Clock Gremlins shuffles triplets up a fifth |
| Slicer · hats | Hat Doubles inserts quick pairs | Paper Shredder chops into tiny rolls |
| Slicer · riff | Low Answer replies an octave down | Mirror Steps reverses alternate steps |
| Slicer · drums | Ghost Notes mixes in shuffled hits | Reel Jam rewinds and drops a fifth |
| Slicer · chord loop | Cut Time shortens each step | Pinball throws fragments up an octave |
| Delay · lead | Sidecar adds a short stereo double | Tin Spring builds a metallic echo |
| Delay · pluck | Clean Eighth repeats every 250 ms | Fifth Lantern climbs in fifths |
| Delay · bass | Quarter Dub gives dark 500 ms echoes | Sinkhole drops an octave per pass |
| Delay · chords | Cross Court bounces left and right | Last Train spaces echoes a second apart |
| Delay · percussion | Triplet Wire repeats every 167 ms | Helix climbs in minor thirds |
| Delay · vocal | Cassette Choir adds a wobbling double | Bad Splice bends the repeats down |
| Space · snare | Drum Booth adds short reflections | Signal Flare adds a late bright wash |
| Space · voice | Vocal Plate leaves the attack clear | Buried Choir darkens the tail |
| Space · piano | Wooden Hall adds a warm decay | Night Ferry holds a dark chord |
| Space · mallet | Air Return adds high reflections | Chapel Bells adds a high octave |
| Space · stab | Back Wall adds a distant reflection | Orbiting Ice holds the shimmer |
| Space · strings | Velvet Stage adds a soft halo | Still Life prints only the reverb and its frozen tail |

Slicer starts at **120 BPM** except Ghost Notes and Reel Jam (90) and Pinball (140). Change BPM to match your loop. The named Delay divisions assume 120 BPM.

## Find a variation you can keep

Every effect has **Mix** in the fourth position and **Seed** and **Vary** at the end of page three. Set Seed to 1, listen, then try 2 or 3. Vary sets the distance from your settings. Turn it down for subtle changes. Return Seed to 0 or Vary to 0 to hear your manual settings again. You can still adjust individual controls with a seed active.

The knobs show the starting values, not the offsets. Save Preset stores those values together with Seed and Vary. Use the same sample, selection and version of the effect to recreate a take. The seed never changes Mix, pitch in semitones, time or grid, tail length or Freeze. Effects with scatter, shuffle or chance still use a repeatable pattern at Seed 0.

## Granular

Try **Glass Dust** on a sustained chord or **Reverse Fog** on a voice. At Mix 100 and Tail 0, the original attack fades out as the first grain fades in. This keeps short hits audible even in reverse. Leave Tail on to hear the full effect on short hits.

- **Size / Density / Pitch / Mix** — grain length, starts per second, transposition and wet level.
- **Scatter / Detune / Reverse / Width** — reach back into the sample, spread the tuning in cents, reverse a percentage of grains and spread them in stereo.
- **Shape / Tail / Seed / Vary** — soften grain edges and stretch the end of the selection into a fading cloud. A seed varies Size, Density, Shape and the four controls on page two.

## Slicer

Start with a loop cut on the downbeat. Set **BPM** to match the recording; the editor does not supply project tempo. Try **Ratchet** on drums. Use a selection longer than one grid step: the first step plays through to fill the buffer.

- **BPM / Grid / Pattern / Mix** — set the clock, choose a division (T means triplet) and choose how to reuse earlier slices. Repeat replaces alternate steps. Stutter takes the previous step. Rewind steps back through history. Shuffle chooses from the previous three.
- **Rolls / Gate / Pitch / Reverse** — retriggers per step, length of each hit, transposition and reverse probability.
- **Chance / Fade / Seed / Vary** — probability of replacing an eligible step and edge fade in milliseconds. A seed varies Rolls, Gate, Reverse, Chance and Fade, and changes the pattern of chance decisions.

## Delay

Try **Slap** for a short reflection or **Octave Relay** for climbing repeats. At 120 BPM, enter 250 ms for eighth notes or 375 ms for dotted eighths.

- **Time / Regen / Tone / Mix** — delay time in milliseconds, feedback, brightness and wet level.
- **Bounce / Pitch / Drift / Drive** — move echoes between channels, transpose each pass, add pitch drift and saturate the feedback. Pitch shifting adds a short moving delay.
- **Width / Tail / Seed / Vary** — stereo spread and extra seconds for echoes. A seed varies Regen, Tone, Bounce, Drift, Drive and Width.

## Space

Try **Small Room** on a short hit. For a sustained wash, select a chord that ends while it is still sounding and load **Permafrost**.

- **Decay / Tone / Diffuse / Mix** — reverb length, brightness, density and wet level.
- **PreDly / Shimmer / Width / LowCut** — delay before reflections, octave-up feedback, stereo spread and bass reduction.
- **Freeze / Tail / Seed / Vary** — End holds the reverb after the input and early reflections enter the tank. Give it a nonzero Tail. A seed varies Decay, Tone, Diffuse and all four controls on page two.

## Install

Use **MOTE-FX.zip** for all four effects and 64 sounds. If you already have the first 16 sounds, **MOTE-FX-48-presets.zip** adds only the 48 in the table. Skip any same-named presets you have saved yourself.

Merge the archive's Effects folders into the card's existing System (or .system) directory. Do not replace that directory. Keep the .ptfx files in Effects/MOTE and the .ptp banks in Effects/Presets/MOTE Granular, MOTE Slicer, MOTE Delay and MOTE Space. Use Load Preset after loading the corresponding effect.

Tail adds seconds to the processed region. Use 0 to preserve length or shorten it if the Tracker reports insufficient sample memory. Mix 0 bypasses the effect and adds no tail. Slicer always preserves length. An effect that produces different left and right channels can turn a mono sample into stereo and use more memory. These plug-ins do not require the MOTE synth.
