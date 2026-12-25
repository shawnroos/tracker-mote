import { makeDials } from './macros.js';
import { abbreviations, address, allBars, cut, demo, gridStep, loopPattern, resizeBars } from './pattern.js';
import { Player } from './player.js';
import { rate, wav } from './sound.js';

const element = id => document.querySelector('#' + id);
const player = new Player();
const worker = new Worker('worker.js', { type: 'module' });
const storageKey = 'cuts-sequence-1';
const state = {
  hits: demo(), preset: 1, bpm: 94, beats: 16, drumBeats: 8,
  scratchGain: 1.05, drumGain: .68, custom: false,
};
let saved;
try {
  saved = JSON.parse(localStorage.getItem(storageKey));
} catch { /* Private browsing can disable storage. */ }
if (saved?.hits?.length >= 64) Object.assign(state, saved);
state.bars ??= allBars(state.beats);

const history = [];
let bank, info, paintDials, mix, timer;
let selected = state.bars[0] * 16;
let draft = cut();
let revision = 0;
let preview = 0;
let pendingPlay = false;
let fileBeats = 8;
let pads = [];

const current = () => state.hits[selected] ?? draft;
const status = message => { element('status').textContent = message; };

function render() {
  clearTimeout(timer);
  revision++;
  element('export').disabled = true;
  element('play').disabled = !player.loop;
  timer = setTimeout(() => {
    worker.postMessage({ type: 'mix', id: revision, state: loopPattern(state) }, []);
    try {
      const { hits, bpm, beats, bars, preset, scratchGain, drumGain } = state;
      localStorage.setItem(storageKey, JSON.stringify({ hits, bpm, beats, bars, preset, scratchGain, drumGain }));
    } catch { /* Audio still works without local storage. */ }
  }, 35);
}

function scope(canvas, samples, repeats, color) {
  const width = canvas.width = Math.round(canvas.clientWidth * devicePixelRatio);
  const height = canvas.height = Math.round(canvas.clientHeight * devicePixelRatio);
  const context = canvas.getContext('2d');
  const beats = mix.bars.length * 4;
  for (let beat = 0; beat < beats; beat++) {
    context.fillStyle = beat % 4 ? '#242720' : '#484b42';
    context.fillRect(Math.floor(beat * width / beats), 0, 1, height);
  }
  context.fillStyle = color;
  const scale = samples.length * repeats / width;
  for (let x = 0; x < width; x++) {
    let peak = 0;
    for (let index = Math.floor(x * scale); index < (x + 1) * scale; index++) {
      peak = Math.max(peak, Math.abs(samples[index % samples.length]));
    }
    const h = Math.max(1, Math.round(Math.min(1, peak * 1.25) * height));
    context.fillRect(x, (height - h) / 2, 1, h);
  }
}

function draw() {
  if (!mix) return;
  scope(element('scratches'), mix.scratch, 1, '#c6f65c');
  scope(element('drums'), mix.drum, mix.bars.length * 4 / state.drumBeats, '#c1c6b7');
}
new ResizeObserver(draw).observe(element('scratches').parentElement);

worker.addEventListener('error', () => status('Could not start CUTS. Check the local build and reload.'));
worker.addEventListener('message', ({ data }) => {
  if (data.type === 'ready') {
    bank = data.bank;
    info = data.info;
    setup();
    return;
  }
  const audition = data.type === 'preview';
  if (data.id !== (audition ? preview : revision)) return;
  if (data.error) return status(data.error);
  if (audition) {
    if (!player.loop) player.audition(data.scratch);
    return;
  }
  mix = { ...data, bars: state.bars };
  element('play').disabled = element('export').disabled = false;
  if (player.loop) player.play(mix.channels, mix.bars);
  draw();
});

async function listen() {
  if (player.loop || pendingPlay) return;
  const id = ++preview;
  try {
    await player.unlock();
    worker.postMessage({ type: 'preview', id, state: {
      preset: state.preset, bpm: state.bpm, beats: 4, hits: [current()],
    } }, []);
  } catch (error) { status(error.message); }
}

let highlighted;
function frame() {
  if (!player.loop) return;
  const phase = player.phase();
  const step = gridStep(player.bars, phase);
  document.body.style.setProperty('--head', (100 * phase) + '%');
  if (highlighted !== pads[step]) {
    highlighted?.classList.remove('now');
    highlighted = pads[step];
    highlighted?.classList.add('now');
    element('position').value = address(step);
  }
  requestAnimationFrame(frame);
}

async function toggle() {
  if (pendingPlay || element('play').disabled) return;
  preview++;
  if (player.loop) {
    player.stop();
    highlighted?.classList.remove('now');
    highlighted = undefined;
    element('position').value = address(state.bars[0] * 16);
  } else {
    pendingPlay = true;
    try {
      await player.unlock();
      player.play(mix.channels, mix.bars);
      frame();
    } catch (error) { status(error.message); }
    finally { pendingPlay = false; }
  }
  document.body.classList.toggle('playing', Boolean(player.loop));
  element('audition').disabled = Boolean(player.loop);
  element('play').textContent = player.loop ? '■ Stop' : '▶ Play';
}

function saveUndo() {
  history.push(structuredClone({ hits: state.hits, beats: state.beats, bars: state.bars, selected }));
  if (history.length > 50) history.shift();
  element('undo').disabled = false;
}

function editor() {
  const hit = current();
  element('selected').textContent = 'Cut ' + address(selected);
  element('remove').textContent = state.hits[selected] ? 'Remove' : 'Add cut';
  element('gesture').value = hit.gesture;
  element('hold').value = hit.hold;
  element('drop').value = Number(hit.drop);
  element('velocity').value = hit.velocity;
  paintDials(hit, bank[state.preset]);
}

function updatePads() {
  for (const [step, pad] of pads.entries()) {
    const hit = state.hits[step];
    const name = hit ? info.gestures[hit.gesture] + (hit.drop ? ' · play on' : '') : 'empty';
    pad.textContent = hit ? abbreviations[hit.gesture] : '·';
    pad.title = address(step) + ' / ' + name;
    pad.setAttribute('aria-label', pad.title);
    pad.setAttribute('aria-pressed', String(step === selected));
    pad.classList.toggle('current', step === selected);
    pad.classList.toggle('on', Boolean(hit));
    pad.classList.toggle('drop', Boolean(hit?.drop));
  }
  editor();
}

function place(step) {
  const last = current();
  if (!state.hits[step]) {
    saveUndo();
    state.hits[step] = structuredClone(last);
    render();
  }
  selected = step;
  updatePads();
  listen();
}

function remove(step) {
  if (!state.hits[step]) return;
  saveUndo();
  if (selected === step) draft = state.hits[step];
  state.hits[step] = undefined;
  updatePads();
  render();
}

function showBars() {
  const bars = state.bars;
  for (const [bar, button] of element('grid').querySelectorAll('.bar-toggle').entries()) {
    const enabled = bars.includes(bar);
    const last = enabled && bars.length === 1;
    button.setAttribute('aria-pressed', String(enabled));
    button.setAttribute('aria-disabled', String(last));
    button.title = last ? 'Keep at least one bar in the loop' : (enabled ? 'Skip' : 'Include') + ' bar ' + (bar + 1);
    button.parentElement.classList.toggle('skipped', !enabled);
  }
  element('loop-count').value = bars.length * 4 + ' beats in loop';
  if (!player.loop) element('position').value = address(bars[0] * 16);
}

function setBars(bars) {
  if (bars.length === 0 || bars.join(',') === state.bars.join(',')) return;
  saveUndo();
  state.bars = bars;
  showBars();
  render();
}

function toggleBar(bar) {
  setBars(allBars(state.beats).filter(index => state.bars.includes(index) !== (index === bar)));
}

function grid() {
  element('short').setAttribute('aria-pressed', String(state.beats === 16));
  element('long').setAttribute('aria-pressed', String(state.beats === 32));
  const grid = element('grid');
  grid.replaceChildren();
  pads = [];
  const ruler = document.createElement('div');
  ruler.classList.add('bar', 'count');
  ruler.innerHTML = '<span></span>' + [1, 2, 3, 4].map(index =>
    '<div class="beat"><b>' + index + '</b><span>e</span><span>+</span><span>a</span></div>').join('');
  grid.append(ruler);
  for (let bar = 0; bar < state.beats / 4; bar++) {
    const row = document.createElement('div');
    row.classList.add('bar');
    const button = document.createElement('button');
    button.classList.add('bar-toggle');
    button.textContent = String(bar + 1).padStart(2, '0');
    button.setAttribute('aria-label', 'Bar ' + (bar + 1) + ' in loop');
    button.addEventListener('click', () => toggleBar(bar));
    row.append(button);
    for (let beat = 0; beat < 4; beat++) {
      const group = document.createElement('div');
      group.classList.add('beat');
      for (let index = 0; index < 4; index++) {
        const step = pads.length;
        const pad = document.createElement('button');
        pad.classList.add('pad');
        pad.addEventListener('click', () => place(step));
        pad.addEventListener('contextmenu', event => {
          event.preventDefault();
          remove(step);
        });
        pads.push(pad);
        group.append(pad);
      }
      row.append(group);
    }
    grid.append(row);
  }
  showBars();
  updatePads();
  render();
}

function changeLength(beats) {
  if (beats === state.beats) return;
  saveUndo();
  state.bars = resizeBars(state.bars, state.beats, beats);
  state.beats = beats;
  if (state.hits.length < beats * 4) state.hits.push(...structuredClone(state.hits));
  selected %= beats * 4;
  grid();
}

function writeHit() {
  state.hits[selected] ??= structuredClone(draft);
  return state.hits[selected];
}

function setup() {
  status('');
  for (const [index, entry] of bank.entries()) element('preset').add(new Option(entry.name, index));
  for (const [index, name] of info.gestures.entries()) {
    element('gesture').add(new Option(abbreviations[index] + ' · ' + name, index));
  }
  paintDials = makeDials(element('macros'), info, (name, value) => {
    const hit = writeHit();
    if (value === undefined) delete hit.values[name];
    else hit.values[name] = value;
    if (pads[selected].classList.contains('on')) paintDials(hit, bank[state.preset]);
    else updatePads();
    render();
  }, saveUndo, listen);
  for (const key of ['preset', 'bpm', 'scratchGain', 'drumGain']) {
    const input = element(key);
    input.value = state[key];
    input.addEventListener(key === 'bpm' ? 'change' : 'input', () => {
      if (!input.validity.valid || !input.value) input.value = state[key];
      state[key] = Number(input.value);
      if (key === 'preset') {
        editor();
        listen();
      }
      render();
    });
  }
  for (const key of ['gesture', 'hold', 'drop', 'velocity']) {
    element(key).addEventListener('change', event => {
      saveUndo();
      const value = Number(event.target.value);
      writeHit()[key] = key === 'drop' ? Boolean(value) : value;
      updatePads();
      listen();
      render();
    });
  }
  element('console').disabled = false;
  grid();
}

element('play').addEventListener('click', toggle);
element('first').addEventListener('click', () => setBars([0]));
element('all').addEventListener('click', () => setBars(allBars(state.beats)));
element('short').addEventListener('click', () => changeLength(16));
element('long').addEventListener('click', () => changeLength(32));
element('audition').addEventListener('click', listen);
element('remove').addEventListener('click', () => state.hits[selected] ? remove(selected) : place(selected));
element('reset').addEventListener('click', () => {
  saveUndo();
  writeHit().values = {};
  updatePads();
  listen();
  render();
});
element('undo').addEventListener('click', () => {
  const last = history.pop();
  selected = last.selected;
  state.hits = last.hits;
  state.beats = last.beats;
  state.bars = last.bars;
  element('undo').disabled = history.length === 0;
  grid();
});
for (const action of ['demo', 'clear']) {
  element(action).addEventListener('click', () => {
    saveUndo();
    selected = 0;
    draft = cut();
    if (action === 'clear') state.hits = Array.from({ length: state.beats * 4 });
    else state.hits = state.beats === 16 ? demo() : [...demo(), ...demo()];
    grid();
  });
}

document.addEventListener('keydown', event => {
  if (event.target.matches('input,select') || event.altKey || event.metaKey || event.ctrlKey || !bank) return;
  if (event.code === 'Space' && (!event.target.matches('button') || event.target.matches('.pad,#play'))) {
    event.preventDefault();
    if (!event.repeat) toggle();
  }
  if (event.key === 'Delete' || event.key === 'Backspace') {
    event.preventDefault();
    remove(event.target.matches('.pad') ? pads.indexOf(event.target) : selected);
  }
});

function chooseLoop() {
  state.custom = element('loop').value === 'file';
  state.drumBeats = state.custom ? fileBeats : 8;
  element('fit').hidden = !state.custom;
  render();
}

element('loop').addEventListener('change', chooseLoop);
element('drumBeats').addEventListener('change', event => {
  fileBeats = Number(event.target.value);
  chooseLoop();
});
element('load').addEventListener('click', () => element('upload').click());
element('upload').addEventListener('change', async event => {
  const file = event.target.files[0];
  if (!file) return;
  event.target.value = '';
  element('load').disabled = true;
  try {
    await loadLoop(file);
  } catch (error) {
    status('Could not load this loop. ' + error.message);
  } finally { element('load').disabled = false; }
});

async function loadLoop(file) {
  if (file.size > 32_000_000) throw new Error('Choose a loop smaller than 32 MB.');
  const context = new OfflineAudioContext(2, 1, rate);
  const buffer = await context.decodeAudioData(await file.arrayBuffer());
  if (buffer.duration > 60) throw new Error('Choose a drum loop of 60 seconds or less.');
  const channels = [0, Math.min(1, buffer.numberOfChannels - 1)].map(channel =>
    new Float32Array(buffer.getChannelData(channel)));
  worker.postMessage({ type: 'drums', channels }, channels.map(channel => channel.buffer));
  const select = element('loop');
  select.options.length = 1;
  select.add(new Option(file.name, 'file'));
  select.value = 'file';
  const guess = Math.round(Math.log2(buffer.duration * state.bpm / 60));
  fileBeats = 2 ** Math.max(0, Math.min(5, guess));
  element('drumBeats').value = fileBeats;
  status('');
  chooseLoop();
}

element('export').addEventListener('click', () => {
  const url = URL.createObjectURL(new Blob([wav(mix.channels)], { type: 'audio/wav' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'CUTS - ' + bank[state.preset].name + ' - ' + state.bpm + ' BPM - ' + mix.bars.length * 4 + ' beats.wav';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30_000);
});
