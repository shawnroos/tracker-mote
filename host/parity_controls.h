// Frozen 0.2.x fixture: move the same controls between the old and new native
// engine and the ARM host, without relying on the object layout or new spec.
#pragma once

namespace host {
template<class Params, class Visit>
void VisitControls(Params& p, Visit visit) {
  visit(p.position); visit(p.size); visit(p.density); visit(p.pitch);
  visit(p.fine); visit(p.texture); visit(p.position_random); visit(p.size_random);
  visit(p.pitch_random); visit(p.jitter); visit(p.spread); visit(p.scan);
  visit(p.cutoff); visit(p.resonance); visit(p.key_track);
  visit(p.attack); visit(p.decay); visit(p.sustain); visit(p.release);
  visit(p.trigger_mode); visit(p.direction); visit(p.volume);
  for (auto& l : p.lfo) {
    visit(l.rate); visit(l.shape); visit(l.sync); visit(l.retrigger);
    visit(l.destination); visit(l.depth);
  }
  for (auto& e : p.env) {
    visit(e.attack); visit(e.decay); visit(e.sustain); visit(e.release);
    for (auto& depth : e.depth) visit(depth);
  }
}
}  // namespace host
