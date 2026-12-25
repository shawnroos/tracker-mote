export function cut(gesture = 0, values = {}, hold = 0, drop = false, velocity = .93) {
  return { gesture, values, hold, drop, velocity };
}

export function demo() {
  const hits = Array.from({ length: 64 });
  // Leave the backbeat room. The final upper-row chirp lets the line through.
  hits[0] = cut(0, { Clock: 11, Travel: .42 });
  hits[6] = cut(6);
  hits[8] = cut(6, { Speed: .42, Push: .58 });
  hits[10] = cut(5, { Travel: -.6 }, 3);
  hits[16] = cut(7, { Clock: 11, Space: .62 });
  hits[22] = cut(1);
  hits[24] = cut(2, { Speed: -.55 });
  hits[28] = cut(10, { Clock: 12 });
  hits[32] = cut(8, { Clock: 11, Travel: .35 });
  hits[38] = cut(3, { Speed: .5 });
  hits[39] = cut(3, { Speed: .5 }, 0, false, .72);
  hits[40] = cut(9, { Clock: 11, Space: .54 });
  hits[46] = cut(6);
  hits[48] = cut(0, { Push: .54 }, 3);
  hits[54] = cut(6, {}, 0, true);
  return hits;
}

export function allBars(beats) {
  return Array.from({ length: beats / 4 }, (_, index) => index);
}

export function resizeBars(bars, from, to) {
  if (bars.length === from / 4) return allBars(to);
  const visible = bars.filter(bar => bar < to / 4);
  return visible.length > 0 ? visible : [0];
}

// Keep the editor's full pattern intact. Only the audio timeline is compact.
export function loopPattern(state) {
  const hits = state.bars.flatMap(bar => state.hits.slice(bar * 16, bar * 16 + 16));
  return { ...state, hits, beats: state.bars.length * 4 };
}

export function gridStep(bars, phase) {
  const step = Math.floor(phase * bars.length * 16);
  return bars[Math.floor(step / 16)] * 16 + step % 16;
}

// Adding a row before the playhead must not replay the previous bar.
// When removing the current row, move to the next enabled one in time.
export function remapPhase(previous, phase, bars) {
  const position = phase * previous.length;
  const current = previous[Math.floor(position)];
  const next = bars.findIndex(bar => bar >= current);
  return (Math.max(0, next) + position % 1) / bars.length;
}

export function address(step) {
  return [String(1 + Math.floor(step / 16)).padStart(2, '0'),
    1 + Math.floor(step / 4) % 4, 1 + step % 4].join('.');
}

export const abbreviations = [
  'BA', 'FW', 'BW', 'ST', 'T1', 'SC', 'CH', 'TR', 'O1', 'O2', 'CR', 'HY',
  'DR', 'PL', 'BS', 'CP', 'T2', 'DL', 'CF', '332', 'LO', 'TF', 'TW', 'BR',
];
