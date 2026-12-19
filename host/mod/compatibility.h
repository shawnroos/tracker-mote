// compatibility — SKAN modulation tests. MIT License (see LICENSE).
#pragma once

#include "fixtures.h"

namespace {

// Two notes, a release and a pitch bend: everything the engine does.
void RenderPerformance(Engine* e, const skan::SampleView& view, std::vector<float>* out,
                       float tempo) {
  float l[kMaxBlockSize], r[kMaxBlockSize];
  for (int k = 0; k < 500; ++k) {
    if (k == 0) e->NoteOn(60.0f, 0.8f, false);
    if (k == 150) e->NoteOn(67.0f, 1.0f, false);
    if (k == 250) e->SetPitchBend(1.5f);
    if (k == 300) e->NoteOff();
    e->Render(view, l, r, kMaxBlockSize, tempo);
    out->insert(out->end(), l, l + kMaxBlockSize);
    out->insert(out->end(), r, r + kMaxBlockSize);
  }
}

void TestOffIsBitIdentical(const Buffer& noise) {
  std::printf("modulation that is not routed changes nothing, bit for bit\n");
  const skan::SampleView view = noise.View(1);
  Engine plain(0);
  plain.params.scan = 0.3f;
  plain.params.size_random = 0.5f;
  plain.params.cutoff = 3000.0f;
  std::vector<float> reference;
  RenderPerformance(&plain, view, &reference, 120.0f);

  struct Variant { const char* name; void (*apply)(Engine*); };
  const Variant variants[] = {
      {"LFOs running at full depth, Destination Off", [](Engine* e) {
         SetLfo(e, 0, 7.0f, skan::LFO_SHAPE_SAMPLE_HOLD, 0, 1.0f, false, true);
         SetLfo(e, 1, 33.0f, skan::LFO_SHAPE_SMOOTH_RANDOM, 0, -1.0f, true, false);
       }},
      {"LFOs routed to every target in turn, Depth 0", [](Engine* e) {
         SetLfo(e, 0, 7.0f, skan::LFO_SHAPE_SQUARE, skan::MOD_TARGET_PITCH + 1, 0.0f);
         SetLfo(e, 1, 0.5f, skan::LFO_SHAPE_SAW, skan::MOD_TARGET_SIZE + 1, 0.0f, false);
       }},
      {"envelopes with other ADSR settings, all depths 0", [](Engine* e) {
         for (int i = 0; i < 2; ++i) {
           e->params.env[i].attack = 0.2f;
           e->params.env[i].decay = 1.0f;
           e->params.env[i].sustain = 0.9f;
           e->params.env[i].release = 3.0f;
         }
       }},
  };
  for (const Variant& variant : variants) {
    Engine e(0);
    e.params.scan = 0.3f;
    e.params.size_random = 0.5f;
    e.params.cutoff = 3000.0f;
    variant.apply(&e);
    std::vector<float> out;
    RenderPerformance(&e, view, &out, 97.0f);
    const bool same = out.size() == reference.size() &&
        std::memcmp(out.data(), reference.data(), out.size() * sizeof(float)) == 0;
    std::printf("  %-52s %s\n", variant.name, same ? "identical" : "DIFFERENT");
    CHECK(same, "%s: the render differs from the unmodulated one", variant.name);
  }
  // The comparison can fail: a routed LFO does change the render.
  Engine routed(0);
  routed.params.scan = 0.3f;
  routed.params.size_random = 0.5f;
  routed.params.cutoff = 3000.0f;
  SetLfo(&routed, 0, 7.0f, skan::LFO_SHAPE_SINE, skan::MOD_TARGET_TEXTURE + 1, 0.01f);
  std::vector<float> out;
  RenderPerformance(&routed, view, &out, 120.0f);
  CHECK(std::memcmp(out.data(), reference.data(), out.size() * sizeof(float)) != 0,
        "an LFO at 1 %% depth must change the render (control for the checks above)");
}

}  // namespace
