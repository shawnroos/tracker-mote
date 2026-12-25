export const rate = 44_100;
export const macros = ['Speed', 'Travel', 'Mark', 'Push', 'Space', 'Clock'];

export function host(wasm) {
  wasm._initialize?.();
  const memory = wasm.memory.buffer;
  const bytes = new Uint8Array(memory);
  const decoder = new TextDecoder();
  function labels(get) {
    const names = [];
    for (let pointer; (pointer = get(names.length));) {
      names.push(decoder.decode(bytes.subarray(pointer, bytes.indexOf(0, pointer))));
    }
    return names;
  }
  const names = labels(wasm.control);
  const controls = names.map((name, index) => ({
    name, min: wasm.minimum(index), max: wasm.maximum(index), initial: wasm.initial(index),
  }));
  const info = { controls, gestures: labels(wasm.gesture), divisions: labels(wasm.division) };

  function load(pcm) {
    if (!wasm.load(pcm.length)) throw new Error('Invalid CUTS sample length.');
    new Int16Array(memory, wasm.input(), pcm.length).set(pcm);
  }

  function render({ hits, beats, bpm }, preset) {
    wasm.reset();
    const frame = step => Math.round(step * 15 * rate / bpm);
    const audio = new Float32Array(frame(beats * 4));
    let cursor = 0;
    let releaseAt = Infinity;
    function fill(end) {
      while (cursor < end) {
        if (cursor === releaseAt) {
          wasm.release();
          releaseAt = Infinity;
        }
        const count = Math.min(end - cursor, releaseAt - cursor, 4096);
        const out = wasm.render(bpm, count);
        audio.set(new Float32Array(memory, out, count), cursor);
        cursor += count;
      }
    }
    for (let step = 0; step < beats * 4; step++) {
      const hit = hits[step];
      if (!hit) continue;
      fill(frame(step));
      for (const [index, control] of controls.entries()) {
        wasm.param(index, hit.values[control.name] ?? preset.settings[control.name] ?? control.initial);
      }
      wasm.hit(60 + hit.gesture + (hit.drop ? 24 : 0), hit.velocity);
      // A tap releases immediately. A replacement hit cancels the old note-off.
      releaseAt = frame(step + hit.hold);
    }
    fill(audio.length);
    for (let index = 0; index < 96; index++) audio[audio.length - 1 - index] *= index / 96;
    return audio;
  }
  return { info, load, render };
}

// Original two-bar break: a falling sine kick, brushed noise and a resonant
// snare. Wrap tails over the downbeat; don't resample the kit as tempo changes.
export function breakbeat(bpm) {
  const step = rate * 15 / bpm;
  const loop = new Float32Array(Math.round(32 * step));
  let seed = 425;
  const noise = () => {
    seed = (Math.imul(seed, 1_664_525) + 1_013_904_223) >>> 0;
    return seed / 2_147_483_648 - 1;
  };
  function strike(at, seconds, voice) {
    const offset = Math.round(step * at);
    let previous = 0;
    for (let index = 0; index < seconds * rate; index++) {
      const n = noise();
      loop[(offset + index) % loop.length] += voice(index / rate, n, n - previous);
      previous = n;
    }
  }
  const sine = phase => Math.sin(phase * 2 * Math.PI);
  const decay = (t, k) => Math.exp(-k * t);
  for (const at of [0, 6, 8.03, 10.12, 16, 19.1, 22, 24, 27.1, 30]) {
    const level = at % 8 === 0 ? .76 : .59;
    strike(at, .48, (t, n) => level * (
      sine(51 * t + 1.68 * (1 - decay(t, 64))) * decay(t, 12) + .26 * n * decay(t, 390)));
  }
  for (const at of [4, 7, 12, 15, 20, 25, 28, 31]) {
    const level = at % 4 === 0 ? 1 : .21;
    strike(at + .045, .31, (t, n, bright) => level * (
      .38 * sine(178 * t + .35 * (1 - decay(t, 80))) * decay(t, 23)
      + (.38 * n + .14 * bright) * decay(t, 22) + .1 * sine(331 * t) * decay(t, 37)));
  }
  for (let at = 0; at < 32; at++) {
    const level = [.114, .028, .078, .047][at % 4];
    strike(at + (at % 2 ? .13 : 0), .25, (t, n, bright) =>
      level * bright * decay(t, at === 14 || at === 26 ? 24 : 85));
  }
  return [loop, loop];
}

export function mix(scratch, drums, { beats, drumBeats, scratchGain, drumGain }) {
  // Interpolate against absolute loop phase to avoid accumulating rounding
  // errors, even for fractional beat lengths at e.g. 93 BPM.
  const length = scratch.length;
  const channels = drums.map(source => {
    const output = new Float32Array(length);
    const increment = (beats / drumBeats) * source.length / length;
    for (let index = 0; index < length; index++) {
      const position = (index * increment) % source.length;
      const frame = Math.floor(position);
      const a = source[frame];
      const b = source[(frame + 1) % source.length];
      const drum = a + (b - a) * (position - frame);
      const x = drum * drumGain + scratch[index] * scratchGain;
      // Transparent below the knee; leave headroom for the WAV.
      output[index] = Math.abs(x) < .78 ? x : Math.sign(x) * (.78 + .2 * Math.tanh((Math.abs(x) - .78) * 5));
    }
    return output;
  });
  return channels;
}

export function wav([left, right]) {
  const data = new DataView(new ArrayBuffer(44 + 4 * left.length));
  const label = (at, value) => {
    for (let index = 0; index < value.length; index++) data.setUint8(at + index, value.codePointAt(index));
  };
  label(0, 'RIFF');
  data.setUint32(4, data.byteLength - 8, true);
  label(8, 'WAVEfmt ');
  data.setUint32(16, 16, true);
  data.setUint16(20, 1, true);
  data.setUint16(22, 2, true);
  data.setUint32(24, rate, true);
  data.setUint32(28, rate * 4, true);
  data.setUint16(32, 4, true);
  data.setUint16(34, 16, true);
  label(36, 'data');
  data.setUint32(40, data.byteLength - 44, true);
  for (const [index, sample] of left.entries()) {
    data.setInt16(44 + 4 * index, Math.round(sample * 32_767), true);
    data.setInt16(46 + 4 * index, Math.round(right[index] * 32_767), true);
  }
  return data.buffer;
}
