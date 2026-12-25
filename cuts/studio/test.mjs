// Run after build.py. Test the shipped host and compiled DSP, not a mock.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { breakbeat, host, macros, mix, rate, wav } from '../../build/cuts/studio/site/sound.js';
import { allBars, cut, demo, gridStep, loopPattern, remapPhase, resizeBars } from '../../build/cuts/studio/site/pattern.js';

const file = name => readFileSync(new URL('../../build/cuts/studio/site/' + name, import.meta.url));
const { instance } = await WebAssembly.instantiate(file('cuts.wasm'));
const engine = host(instance.exports);
const bank = JSON.parse(file('bank.json'));
const load = index => engine.load(new Int16Array(Uint8Array.from(file(index + '.pcm')).buffer));
const audible = samples => samples.some(sample => Math.abs(sample) > .001);
const render = (hits, beats = 2, bpm = 94, preset = 1) =>
  engine.render({ hits, beats, bpm }, bank[preset]);

assert.equal(bank.length, 32);
assert.equal(engine.info.gestures.length, 24);
assert.equal(engine.info.divisions.length, 30);
for (const [index, entry] of bank.entries()) {
  load(index);
  const audio = render([cut()], 1, 120, index);
  assert.ok(audible(audio) && audio.every(Number.isFinite), entry.name);
}
load(1);
for (const [index, gesture] of engine.info.gestures.entries()) {
  for (const release of [true, false]) {
    const audio = render([cut(index, {}, 0, release)]);
    assert.ok(audible(audio) && audio.every(Number.isFinite), gesture);
  }
}

const baseline = render([cut(7)]);
assert.ok(!audible(baseline.subarray(rate / 2)), 'tap must finish');
assert.ok(audible(render([cut(7, {}, 4)]).subarray(rate / 2)), 'hold must sustain');
for (const [index, macro] of macros.entries()) {
  const value = [1, -.8, .35, .7, .2, 11][index];
  const changed = render([cut(7, { [macro]: value })]);
  assert.ok(changed.some((sample, frame) => Math.abs(sample - baseline[frame]) > .01), macro);
}

const pattern = demo();
const first = loopPattern({ hits: pattern, bars: [0] });
const pair = loopPattern({ hits: pattern, bars: [0, 2] });
assert.equal(first.beats, 4);
assert.equal(pair.beats, 8);
assert.deepEqual(render(first.hits, first.beats), render(pattern.slice(0, 16), 4));
assert.deepEqual(render(pair.hits, pair.beats), render([...pattern.slice(0, 16), ...pattern.slice(32, 48)], 8));
assert.deepEqual(pattern, demo(), 'disabled bars must retain their hits');
assert.equal(gridStep([0, 2], .5), 32);
assert.equal(gridStep([7], .9375), 127);
assert.equal(remapPhase([0], .5, [0, 1]), .25);
assert.equal(remapPhase([2], .5, [0, 2]), .75);
assert.equal(remapPhase([0, 1], .75, [0]), .5);
assert.deepEqual(resizeBars([6], 32, 16), [0]);
assert.deepEqual(resizeBars([0], 16, 32), [0]);
assert.deepEqual(resizeBars(allBars(16), 16, 32), allBars(32));

for (const beats of [16, 32]) {
  const bpm = 94;
  const hits = beats === 16 ? demo() : [...demo(), ...demo()];
  const scratch = render(hits, beats, bpm);
  assert.equal(scratch.length, Math.round(rate * beats * 60 / bpm));
  assert.deepEqual(scratch, render(hits, beats, bpm));
  const drums = breakbeat(bpm);
  const options = { beats, drumBeats: 8, scratchGain: 1.05, drumGain: .68 };
  const channels = mix(scratch, drums, options);
  assert.ok(channels[0].every(sample => Number.isFinite(sample) && Math.abs(sample) < 1));
  assert.ok(!audible(mix(scratch, drums, { ...options, scratchGain: 0, drumGain: 0 })[0]));
  const bytes = Buffer.from(wav(channels));
  assert.equal(bytes.length, 44 + scratch.length * 4);
  if (beats === 16 && process.argv[2]) assert.deepEqual(bytes, readFileSync(process.argv[2]));
}
console.log('32 presets, 48 pads, 6 macro changes, tap, hold, bar selection, phase, 16/32 beats and WAV passed.');
