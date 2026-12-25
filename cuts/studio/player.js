import { rate } from './sound.js';
import { remapPhase } from './pattern.js';

// The browser resamples the finished mix to the output device. Never run the
// deck at the device rate or schedule individual notes from a JS timer.
export class Player {
  context;
  loop;
  preview;

  async unlock() {
    this.context ??= new AudioContext();
    if (this.context.state !== 'running') await this.context.resume();
  }

  phase(at = this.context.currentTime) {
    return ((at - this.origin) / this.duration) % 1;
  }

  source(channels, at, loop) {
    const context = this.context;
    const buffer = context.createBuffer(channels.length, channels[0].length, rate);
    for (const [index, channel] of channels.entries()) buffer.copyToChannel(channel, index);
    const source = context.createBufferSource();
    source.loop = loop;
    source.buffer = buffer;
    const gain = context.createGain();
    source.connect(gain).connect(context.destination);
    gain.gain.setValueAtTime(0, at);
    gain.gain.linearRampToValueAtTime(1, at + (loop ? .008 : .001));
    return { source, gain: gain.gain };
  }

  fade(track, at) {
    if (!track) return;
    track.gain.cancelScheduledValues(at);
    track.gain.setValueAtTime(track.gain.value, at);
    track.gain.linearRampToValueAtTime(0, at + .008);
    track.source.stop(at + .009);
  }

  play(channels, bars) {
    const at = this.context.currentTime;
    const phase = this.loop ? remapPhase(this.bars, this.phase(at), bars) : 0;
    const next = this.source(channels, at, true);
    this.fade(this.preview, at);
    this.preview = undefined;
    this.fade(this.loop, at);
    this.duration = next.source.buffer.duration;
    this.bars = bars;
    const offset = phase * this.duration;
    this.origin = at - offset;
    next.source.start(at, offset);
    this.loop = next;
  }

  audition(audio) {
    const at = this.context.currentTime;
    this.fade(this.preview, at);
    this.preview = this.source([audio], at, false);
    this.preview.source.start(at);
  }

  stop() {
    if (!this.context) return;
    this.fade(this.loop, this.context.currentTime);
    this.fade(this.preview, this.context.currentTime);
    this.loop = this.preview = undefined;
  }
}
