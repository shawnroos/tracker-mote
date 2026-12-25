// A small mono host for the same Deck used by the CE plug-in. The factory
// bank is mono, PCM16 at 44.1 kHz; both channels of Deck are identical.
#include "../deck.h"

namespace {
cuts::Deck deck;
cuts::SampleView sample;
int16_t pcm[4 * 44100];
float left[4096], right[4096];
}

#define API extern "C" __attribute__((visibility("default")))

API int16_t* input() { return pcm; }
API bool load(unsigned frames) {
    if (frames < 2 || frames > sizeof(pcm) / sizeof(*pcm)) return false;
    sample = cuts::SampleView::Make(pcm, frames, 1, 44100, 60, cuts::rate);
    return true;
}
API void reset() { deck = cuts::Deck{}; }
API void param(unsigned i, float value) {
    if (i < cuts::Count) deck.set(i, value);
}
API void hit(int note, float velocity) { deck.trigger(note, velocity); }
API void release() { deck.release(); }

API float* render(float tempo, unsigned frames) {
    if (frames > 4096) return nullptr;
    for (unsigned i = 0; i < frames; i += 128)
        deck.render(sample, tempo, left + i, right + i, std::min(128u, frames - i));
    return left;
}

// Keep names, units and ranges in the engine rather than a second table.
API const char* gesture(unsigned i) { return i < cuts::CutCount ? cuts::scores[i].name : nullptr; }
API const char* division(unsigned i) { return i <= cuts::lastClock ? cuts::clocks[i].name : nullptr; }
API const char* control(unsigned i) { return i < cuts::Count ? cuts::knobs[i].name : nullptr; }
API float minimum(int i) { return cuts::knobs[i].lo; }
API float maximum(int i) { return cuts::knobs[i].hi; }
API float initial(int i) { return cuts::knobs[i].initial; }
