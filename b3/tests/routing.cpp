// Drive CE's allocator. Compare uninterrupted stereo, not private key indices.
#include "fixture.h"
#define B3_HOST
#include "../plugin.cpp"
#include <algorithm>
#include <array>
#include <cassert>
#include <set>

using Frame = std::array<std::array<float, b3::block>, 2>;
using Take = std::vector<Frame>;

struct Rig {
    std::shared_ptr<FakePatch> patch;
    std::shared_ptr<InstrumentImpl> inst;
    int calls = 0;
    std::array<float, 4> cache{};

    explicit Rig(int slots) : inst(makeInstrument<Organ>(slots, patch)) {
        // CE replays the stored parameters to *all* slots after growth.
        patch->meta.params.resize(b3::count);
        patch->knobs.resize(b3::count);
        patch->pressure = [this](int lane, float value) {
            ++calls;
            if (std::abs(cache.at(lane) - value) <= .1f) return;
            cache[lane] = value;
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

static void resizing() {
    Rig a(3), ref(3);
    for (auto* r : {&a, &ref}) {
        r->knob(b3::Release, 410);
        r->chord();
        r->record();
        assert(r->pressure(48, 80));
    }
    a.inst->setVoiceCount(2);
    assert(a.record() == ref.record());
    a.lift(55);
    ref.lift(55);
    assert(a.record() == ref.record());
    a.inst->setVoiceCount(3);
    assert(a.record() == ref.record());
    assert(a.pressure(64, 23) && ref.pressure(64, 23));
    assert(a.record() == ref.record());
    a.inst->setVoiceCount(2);
    a.inst->setVoiceCount(1);
    assert(a.connected() == std::set<int>{64});
    a.lift(64);
    assert(a.connected().empty());
    a.inst->setVoiceCount(0);
    a.inst->setVoiceCount(2);
    assert(a.connected().empty() && !a.pressure(64, 12));
    assert((ref.connected() == std::set<int>{48, 64}));
}

static void swaps() {
    std::array<int, 3> order{0, 1, 2};
    constexpr int chord[]{48, 55, 64}, next[]{50, 57, 65};
    do {
        for (int spacing : {0, 1, 5}) for (int slots : {2, 3}) {
            Rig r(slots);
            r.chord();
            r.record();
            std::set<int> expected{48, 55, 64};
            for (int i : order) {
                r.lift(chord[i]);
                expected.erase(chord[i]);
                assert(r.connected() == expected);
                r.record(spacing);
                r.play(next[i]);
                expected.insert(next[i]);
                assert(r.connected() == expected);
                r.record(spacing);
            }
            if (slots == 2) {
                r.play(next[order[0]]); // re-strike moves this key to newest
                r.play(72);
                expected.insert(72);
                expected.erase(next[order[1]]);
                r.lift(next[order[1]]);
                assert(r.connected() == expected);
            }
            MidiEvent stop{.type = MidiEvent::Type::kControlChange, .channel = 1, .data = {}};
            stop.data.controlChange.id = MidiEvent::Data::ControlChange::kAllNotesOffCC;
            r.inst->onMidiEvent(stop, MidiSource::Type::kExternalPort, 0);
            assert(r.connected().empty() && !r.pressure(55, 55));
            for (int i = 0; i < 160 && !r.inst->isIdle(); ++i) r.record(1);
            assert(r.inst->isIdle());
        }
    } while (std::next_permutation(order.begin(), order.end()));
}

// Separate strict probe: CE can suppress an identical pressure event on
// every subscribed slot. Never "fix" that by pressing the new key early.
static Take latePressure(int slots, bool repeat) {
    Rig r(slots);
    r.play(48);
    r.play(55);
    r.record();
    assert(r.pressure(55, 127));
    r.record();
    r.play(64);
    r.record();
    r.lift(48);
    r.lift(55);
    r.record();
    if (repeat) assert(r.pressure(64, 127));
    return r.record();
}

int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "--strict-repeat") {
        auto plain = latePressure(3, false), repeat = latePressure(3, true);
        assert(plain != repeat && plain == latePressure(2, false));
        assert(repeat == latePressure(2, true) && "CE suppressed unchanged pressure");
        return 0;
    }
    assert(argc == 1);
    resizing();
    swaps();
    puts("CE: pressure and tails across resizes, 36 chord swaps, re-strike, stale off, CC123, idle passed");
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
