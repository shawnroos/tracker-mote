// Drive CE's allocator. Compare uninterrupted stereo, not private key indices.
#include "fixture.h"
#define B3_HOST
#include "../plugin.cpp"
#include <array>
#include <cassert>
#include <set>

using Frame = std::array<std::array<float, b3::block>, 2>;
using Take = std::vector<Frame>;

struct Rig {
    std::shared_ptr<FakePatch> patch;
    std::shared_ptr<InstrumentImpl> inst;
    int calls = 0;

    explicit Rig(int slots) : inst(makeInstrument<Organ>(slots, patch)) {
        // CE replays the stored parameters to *all* slots after growth.
        patch->meta.params.resize(b3::count);
        patch->knobs.resize(b3::count);
        patch->pressure = [this](int lane, float value) {
            ++calls;
            inst->onParamChange(b3::PressureIn, value / Patch::kMaxMacroValue,
                                Patch::ParamChangeSource::kMacro, lane);
        };
        knob(b3::Source1, b3::Pressure);
        knob(b3::Target1, 0); // Drawbars
        knob(b3::Depth1, .75f);
        knob(b3::PressureIn, 0);
    }
    void knob(int id, float value) {
        patch->knobs[id] = value;
        inst->onParamChange(id, value, Patch::ParamChangeSource::kKnob, std::nullopt);
    }
    void play(int note) { on(*inst, note, 90); }
    void lift(int note) { off(*inst, note); }
    void chord() { for (int note : {48, 55, 64}) play(note); }
    Take record(int blocks = 6) {
        Take pcm(blocks);
        for (auto& frame : pcm)
            inst->renderAudioBuffer(std::nullopt, {AudioBufferRef(frame[0]), AudioBufferRef(frame[1])}, {});
        return pcm;
    }
    std::set<int> connected() const {
        std::set<int> notes;
        for (auto& group : b3::groups) if (group.patch == patch.get()) {
            for (auto& lane : group.part.wiring.lanes)
                if (lane.connected) assert(notes.insert(lane.note).second);
            assert(int(notes.size()) == __builtin_popcount(group.part.held));
            return notes;
        }
        std::abort();
    }
    bool pressure(int note, int value) {
        calls = 0;
        send(*inst, MidiEvent::Type::kPolyAftertouch, note, value);
        return calls > 0;
    }
};

static Take knobTake(int slots, bool change) {
    Rig r(slots);
    r.play(48);
    r.record();
    if (change) r.knob(b3::PressureIn, .75f);
    r.play(55);
    return r.record(16);
}

static bool growth() {
    Rig a(2), ref(3);
    a.chord();
    ref.chord();
    assert(a.record() == ref.record());
    a.inst->setVoiceCount(3);
    bool exact = a.record() == ref.record();
    for (int note : {48, 55, 64}) {
        a.lift(note);
        ref.lift(note);
        if (a.record() != ref.record() || a.connected() != ref.connected()) exact = false;
    }
    return exact;
}

static bool subscriber() {
    Rig r(2), ref(3);
    for (auto* part : {&r, &ref}) {
        part->chord();
        part->record();
        part->lift(48);
        part->lift(64);
        part->record();
        assert(part->pressure(55, 31));
    }
    assert(r.record() == ref.record());
    r.inst->setVoiceCount(3);
    bool exact = r.record() == ref.record();
    bool received = r.pressure(55, 92);
    assert(ref.pressure(55, 92));
    return received && exact && r.record() == ref.record();
}

static bool chronology() {
    Rig r(3);
    r.chord();
    r.record();
    r.lift(48);
    r.record();
    r.play(60);
    r.record();
    r.lift(64);
    r.record();
    r.inst->setVoiceCount(2);
    r.play(62);
    r.play(70);
    r.lift(55); // stale note-off
    return r.connected() == std::set<int>{60, 62, 70};
}

int main() {
    int failures = 0;
    auto check = [&](const char* name, bool passed) {
        printf("%s: %s\n", passed ? "PASS" : "FAIL", name);
        failures += !passed;
    };
    auto ref = knobTake(3, true);
    assert(ref != knobTake(3, false));
    check("Pressure In changed between strikes", knobTake(2, true) == ref);
    check("2 -> 3 retains chord, stereo and individual releases", growth());
    check("2 -> 3 retains live pressure and surviving subscriber", subscriber());
    check("3 -> 2 steals oldest, not lowest physical lane", chronology());
    return failures != 0;
}
