import { breakbeat, host, mix } from './sound.js';

async function fetchFile(name) {
  const response = await fetch(name);
  if (!response.ok) throw new Error('Cannot load ' + name);
  return response;
}

const moduleFile = await fetchFile('cuts.wasm');
const { instance } = await WebAssembly.instantiate(await moduleFile.arrayBuffer());
const engine = host(instance.exports);
const bankFile = await fetchFile('bank.json');
const bank = await bankFile.json();
const samples = new Map();
let custom;
let current;
let kit;
let kitTempo;
postMessage({ type: 'ready', info: engine.info, bank });

globalThis.addEventListener('message', ({ data }) => {
  processMessage(data).catch(error => {
    postMessage({ type: data.type, id: data.id, error: error.message });
  });
});

async function processMessage(data) {
  const { type, id, state } = data;
  if (type === 'drums') {
    custom = data.channels;
    return;
  }
  const key = state.preset;
  if (!samples.has(key)) {
    const file = await fetchFile(key + '.pcm');
    samples.set(key, new Int16Array(await file.arrayBuffer()));
  }
  if (current !== key) {
    engine.load(samples.get(key));
    current = key;
  }
  const scratch = engine.render(state, bank[key]);
  if (type === 'preview') {
    postMessage({ type, id, scratch }, [scratch.buffer]);
    return;
  }
  if (kitTempo !== state.bpm) {
    kit = breakbeat(state.bpm);
    kitTempo = state.bpm;
  }
  const drums = state.custom ? custom : kit;
  const channels = mix(scratch, drums, state);
  postMessage({ type, id, channels, scratch, drum: drums[0] },
    [scratch.buffer, ...channels.map(channel => channel.buffer)]);
}
