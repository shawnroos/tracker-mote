#include "fixture.h"
#define B3_HOST
#include "../plugin.cpp"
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

int main() {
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
    assert(!s.held && t.held == 1);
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
