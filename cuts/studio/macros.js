import { macros } from './sound.js';

const arc = 75;
const dial = `<span class="dial">
  <svg viewBox="0 0 80 80" aria-hidden="true">
    <g fill="none" stroke-width="3" pathLength="100" stroke="#4c5147" stroke-dasharray="75 100">
      <circle cx="40" cy="40" r="36" pathLength="100"/>
      <circle class="arc" cx="40" cy="40" r="36" pathLength="100" stroke="#c6f65c"/>
    </g>
    <circle cx="40" cy="40" r="29" fill="#353931" stroke="#545949"/>
    <path class="pointer" d="M52 40H67" stroke="#f4f4e9" stroke-width="3"/>
  </svg>
  <input type="range">
</span><output></output>`;

export function makeDials(container, info, change, begin, audition) {
  const format = {
    Speed: v => (2 ** v).toFixed(2) + '×',
    Travel: v => Math.round(120 * 2 ** v) + ' ms',
    Clock: v => info.divisions[v],
  };
  const update = macros.map(name => {
    const spec = info.controls.find(c => c.name === name);
    const label = document.createElement('label');
    label.classList.add('macro');
    label.innerHTML = name + dial;
    const input = label.querySelector('input');
    const output = label.querySelector('output');
    const ring = label.querySelector('.arc');
    const pointer = label.querySelector('.pointer');
    Object.assign(input, { min: spec.min, max: spec.max, step: name === 'Clock' ? 1 : .001 });
    input.setAttribute('aria-label', name);
    let drag;
    input.addEventListener('pointerdown', event => {
      if (event.button !== 0) return;
      event.preventDefault();
      input.focus();
      input.setPointerCapture(event.pointerId);
      drag = { y: event.clientY, value: input.valueAsNumber };
    });
    input.addEventListener('pointermove', event => {
      if (!drag || !input.hasPointerCapture(event.pointerId)) return;
      const before = input.value;
      input.value = drag.value + (drag.y - event.clientY) * (spec.max - spec.min) / (event.shiftKey ? 1200 : 160);
      if (before === input.value) return;
      if (!drag.changed) begin();
      drag.changed = true;
      change(name, input.valueAsNumber);
    });
    input.addEventListener('lostpointercapture', () => {
      if (drag?.changed) audition();
      drag = undefined;
    });
    input.addEventListener('input', () => {
      begin();
      change(name, input.valueAsNumber);
    });
    input.addEventListener('change', audition);
    input.addEventListener('dblclick', () => {
      begin();
      change(name);
      audition();
    });
    container.append(label);
    return (hit, preset) => {
      const value = hit.values[name] ?? preset.settings[name] ?? spec.initial;
      input.value = value;
      const fraction = (value - spec.min) / (spec.max - spec.min);
      ring.setAttribute('stroke-dasharray', (arc * fraction) + ' 100');
      pointer.setAttribute('transform', 'rotate(' + (270 * fraction) + ' 40 40)');
      output.value = format[name]?.(value) ?? (100 * value).toFixed(1) + '%';
      input.setAttribute('aria-valuetext', output.value);
    };
  });
  return (hit, preset) => {
    for (const paint of update) paint(hit, preset);
  };
}
