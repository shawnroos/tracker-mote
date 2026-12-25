# CUTS studio

A local sequencer for the single CUTS deck. It uses the C++ voice in
`cuts/deck.h`, not an emulation of the Tracker firmware. The Web Worker
renders a complete loop at 44.1 kHz. Playback and export use the same stereo
mix. The deck starts fresh at the downbeat; the loop boundary cuts off tails.

From the CUTS checkout, with Python 3, Zig 0.14.1 (or uv) and Node 22.12+:

```sh
python3 cuts/studio/build.py
node cuts/studio/test.mjs
python3 -m http.server 8814 --bind 127.0.0.1 --directory build/cuts/studio/site
```

Open http://127.0.0.1:8814. The build reads the revised local factory bank
in `build/cuts/crate/repress` (or pass `--bank PATH` to a folder with
`bank.json`, `Credits.txt` and `System/Synths/Samples/CUTS`). No downloads
of sample material or Tracker connection are needed. Use `--assets-only`
to refresh the site after editing JS, CSS or HTML. To compare the untouched
starter export, pass its WAV path to the test as the first argument.

- **First bar** loops just the first four beats. Tap row numbers to add or
  skip bars, even during playback. **All bars** brings the full loop back.
  Skipped bars stay editable. Playback and WAV export use only the enabled
  bars in order, with the drum bed running continuously from beat one.
- Tap an empty pad to copy the current hit. Select a lit pad to edit it.
  Each row is a bar of 16 sixteenth notes. Going to 32 beats for the first
  time doubles the pattern; shortening it hides the second half.
- Pick a gesture, set its gate and choose **Play on** to release into the
  recording. Every hit chokes the previous one. Drag dials vertically
  (Shift for fine changes); double-click to remove one override. Speed
  snaps to divisions when Clock is not Free, just like on the Tracker.
- The preset applies to the whole sequence. Unedited controls follow
  the preset; explicit per-hit settings stay until reset.
- Use ↑ beside Drum loop for your own trimmed audio. Set the original
  beat count to fit the loop. Playback speed and pitch change together.
  Pattern, preset, tempo and levels are remembered in this browser;
  imported audio stays in memory only. Reload it after a refresh.
- Export WAV writes one cycle as 44.1 kHz, 16-bit stereo. Set a level to
  zero to export the other track alone.
