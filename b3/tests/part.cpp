#include "fixture.h"
#define B3_HOST
#include "../plugin.cpp"
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>

static b3::Part& state(FakePatch* patch) {
    for (auto& g : b3::groups) if (g.patch == patch) return g.part;
    std::abort();
}

static float render(InstrumentImpl& inst) {
    float l[b3::block], r[b3::block];
    inst.renderAudioBuffer(std::nullopt, {AudioBufferRef(l), AudioBufferRef(r)}, {});
    float peak = 0;
    for (int i = 0; i < b3::block; ++i) {
        assert(std::isfinite(l[i]) && std::isfinite(r[i]) && std::abs(l[i]) < 1 && std::abs(r[i]) < 1);
        peak = std::max(peak, std::abs(l[i]));
    }
    return peak;
}

using StereoBlock = std::array<std::array<float, b3::block>, 2>;
using Chord = std::array<int, 3>;

static std::vector<StereoBlock> pressureTake(int slots, Chord release, bool pressure) {
    std::shared_ptr<FakePatch> patch;
    auto inst = makeInstrument<Organ>(slots, patch);
    // CE chooses the pressure recipients. Model the bank's Pressure In
    // modifier and PatchImpl's suppression of unchanged per-lane values.
    std::array<float, 3> previous{};
    int calls = 0;
    patch->pressure = [&](int lane, float value) {
        ++calls;
        if (std::abs(previous.at(lane) - value) <= .1f) return;
        previous[lane] = value;
        inst->onParamChange(b3::PressureIn, value / Patch::kMaxMacroValue,
                            Patch::ParamChangeSource::kMacro, lane);
    };
    auto set = [&](int id, float value) {
        inst->onParamChange(id, value, Patch::ParamChangeSource::kKnob, std::nullopt);
    };
    set(b3::Source1, b3::Pressure);
    set(b3::Target1, 0); // Drawbars
    set(b3::Depth1, .75f);
    set(b3::Release, 180); // Released keys must not follow later pressure.
    on(*inst, 48, 62);
    on(*inst, 55, 94);
    on(*inst, 64, 117);
    for (int i = 0; i < 5; ++i) render(*inst);

    std::vector<StereoBlock> audio;
    for (int note : release) {
        off(*inst, note);
        for (int value : {127, 127, 40, 0}) {
            calls = 0;
            if (pressure) {
                send(*inst, MidiEvent::Type::kPolyAftertouch, release.back(), value);
                assert((calls > 0) == (note != release.back()) && "pressure lost or still routed after last off");
            }
            auto& out = audio.emplace_back();
            inst->renderAudioBuffer(std::nullopt, {AudioBufferRef(out[0]), AudioBufferRef(out[1])}, {});
        }
    }
    // Leave different pressure values cached on the two slots, then repeat
    // the earlier value on a fresh triad. Only one slot gets a new parameter.
    auto chord = [&] {
        for (int n : {48, 55, 64}) on(*inst, n, 100);
    };
    inst->reset();
    set(b3::Release, 0);
    chord();
    if (pressure) send(*inst, MidiEvent::Type::kPolyAftertouch, 55, 100);
    off(*inst, 48);
    if (pressure) send(*inst, MidiEvent::Type::kPolyAftertouch, 55, 44);
    MidiEvent stop{.type = MidiEvent::Type::kControlChange, .channel = 1, .data = {}};
    stop.data.controlChange.id = MidiEvent::Data::ControlChange::kAllNotesOffCC;
    inst->onMidiEvent(stop, MidiSource::Type::kExternalPort, 0);
    assert(!state(patch.get()).held);
    chord();
    if (pressure) send(*inst, MidiEvent::Type::kPolyAftertouch, 55, 100);
    for (int i = 0; i < 6; ++i) {
        auto& out = audio.emplace_back();
        inst->renderAudioBuffer(std::nullopt, {AudioBufferRef(out[0]), AudioBufferRef(out[1])}, {});
    }
    // A subscriber may have no sound in its own physical slot. CE must
    // assign a new strike to its free peer, not reuse the only subscriber.
    off(*inst, 48);
    on(*inst, 50, 92);
    off(*inst, 64);
    off(*inst, 55);
    for (int i = 0; i < 5; ++i) render(*inst);
    on(*inst, 57, 100);
    calls = 0;
    send(*inst, MidiEvent::Type::kPolyAftertouch, 57, 35);
    assert(calls == 2 && "the new strike reused the only pressure slot");
    return audio;
}

static void checkPressure() {
    Chord order{48, 55, 64};
    do {
        auto ref = pressureTake(3, order, true);
        assert(ref != pressureTake(3, order, false));
        assert(ref == pressureTake(2, order, true) && "pressure changed held keys or release tails");
    } while (std::next_permutation(order.begin(), order.end()));
    puts("CE pressure: all six release orders, repeated values, release tails and final off passed");
}

int main() {
    checkPressure();
    std::shared_ptr<FakePatch> pa, pb;
    auto a = makeInstrument<Organ>(4, pa);
    auto b = makeInstrument<Organ>(4, pb);
    auto& s = state(pa.get());
    auto& t = state(pb.get());
    assert(&s != &t);
    for (int i = 0; i < 4; ++i) {
        on(*a, 60 + i, 100);
        assert(s.held == (2u << i) - 1);
    }
    assert(render(*a) > .01f && s.frame == 128 && !t.frame);
    on(*b, 48, 100);
    assert(render(*b) > .01f && t.held == 1 && t.frame == 128);
    float before = s.envelope;
    on(*a, 72, 100);
    off(*a, 60); // CE must not forward this to the new owner
    assert(s.held == 15 && before == s.envelope);
    off(*a, 72);
    assert(s.held == 14); // stolen key did not reappear
    off(*a, 61);
    off(*a, 63);
    assert(s.held == 4);
    for (int i = 0; i < 6; ++i) assert(render(*a) > .01f);
    assert(s.frame == 7 * 128 && t.frame == 128);
    a->setVoiceCount(2);
    assert(s.held && t.held == 1); // Third key still fits in two host slots.
    off(*a, 62);
    assert(!s.held);
    a->reset();
    assert(!s.frame && !s.held && s.charge == 1);
    on(*a, 41, 100);
    assert(render(*a) > .01f);
    a->assignPatch(std::make_shared<FakePatch>());
    // Same-type reassignment preserves CE's post-tail countdown, not our old sound.
    for (int i = 0; i < 32; ++i) assert(render(*a) == 0);
    assert(a->isIdle());
    a->assignPatch(pa);
    assert(state(pa.get()).frame == 0 && state(pa.get()).held == 0);
    off(*b, 48);
    for (int i = 0; i < 60 && !b->isIdle(); ++i) render(*b);
    assert(b->isIdle() && t.charge == 1);
    // Delayed lanes must already be reserved in CE. Releasing the last
    // finger before it lands must not wake a new note or its long tail.
    b->onParamChange(b3::Spread,48.f,Patch::ParamChangeSource::kMacro,std::nullopt);
    b->onParamChange(b3::Touch,1.f,Patch::ParamChangeSource::kMacro,std::nullopt);
    b->onParamChange(b3::Release,3000.f,Patch::ParamChangeSource::kKnob,std::nullopt);
    for (int n = 60; n < 64; ++n) on(*b,n,100);
    assert(t.held == 15 && t.hand.position > .5f);
    render(*b);
    off(*b,63);
    assert(t.held == 7);
    on(*b,70,100);
    assert(t.held == 15);
    off(*b,63);
    assert(t.held == 15);
    b->reset();
    assert(t.held == 0 && t.hand.position == 0);
    for (int n = 0; n < 24; ++n) assert(render(*b) == 0);
    a.reset();
    b.reset();
    for (auto& g : b3::groups) assert(!g.patch && !g.members);
    puts("CE allocator: 4 lanes, shared post, 2 parts, steal, shrink, reset, rebind, sleep and teardown passed");
}
