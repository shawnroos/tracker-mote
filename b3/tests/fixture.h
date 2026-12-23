#pragma once
// Minimal host doubles adapted from Tracker DRMS's CE routing probe.
// CE owns all note allocation, event dispatch, summing and post-processing.
#include "InstrumentImpl.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"

#include <cstdio>
#include <functional>
#include <string>
#include <vector>

using namespace polysynth;

// ---- fakes that take no part in routing -----------------------------------

class FakePatch final : public Patch
{
  public:
    Metadata meta;
    FakePatch() { meta.instrumentTypeId = 1; meta.supportsIdleSleep = true; }
    std::vector<optional_paramvalue_t> knobs;
    optional_paramvalue_t getParamValue(int id) const override {
        return size_t(id) < knobs.size() ? knobs[id] : std::nullopt;
    }
    tiny_optional<float> getParamValueEditMapped(int) const override { return {}; }
    void setParamValueEditMapped(int, tiny_optional<float>, ParamChangeSource) override {}
    optional_paramvalue_t getParamFinalValue(int id) const override { return getParamValue(id); }
    void setParamValue(int, optional_paramvalue_t, ParamChangeSource) override {}
    void subscribeParamUpdates(std::weak_ptr<ParamChangeListener>) override {}
    void unsubscribeParamUpdates(const ParamChangeListener&) override {}
    void startBatchUpdate() override {}
    void finishBatchUpdate() override {}
    optional_paramvalue_t getMacroValue(int) const override { return {}; }
    std::function<void(int, float)> pressure;
    void setMacroValue(int id, optional_paramvalue_t value, tiny_optional<int> lane) override {
        if (pressure && id == *SystemMacroId::kPressure) pressure(*lane, *value);
    }
    void setMacroModifier(int, int, tiny_optional<int>) override {}
    void setMacroModifierAmount(int, int, float) override {}
    tiny_optional<float> getMacroModifierAmount(int, int) override { return {}; }
    void clearMacroModifiers() override {}
    void changeMacroModifierAmount(int, int, paramvalue_t) override {}
    void setMacroBipolar(int, bool) override {}
    void setMacroDisplayName(int, std::string) override {}
    const Sample* getSample(int) const override { return nullptr; }
    LoadStatus loadSample(int, const std::string&) override { return {}; }
    const Metadata& getMetadata() const override { return meta; }
    const Sequencer& getSequencer() const override { std::abort(); }
    void setSequence(const Sequencer::Sequence&, int) override {}
    void setSequencerConfig(const Sequencer::Config&) override {}
};

std::shared_ptr<const InstrumentType> InstrumentTypeRegistry::getInstrumentType(int typeId) const
{
    auto it = instrumentTypes.find(typeId);
    return it == instrumentTypes.end() ? nullptr : it->second;
}
void InstrumentTypeRegistry::addInstrumentType(int typeId, std::unique_ptr<InstrumentType> t)
{
    instrumentTypes[typeId] = std::move(t);
}
int InstrumentTypeRegistry::getFallbackSynthTypeId() const { return 1; }

template<class V>
std::shared_ptr<InstrumentImpl> makeInstrument(int voiceCount, std::shared_ptr<FakePatch>& patch)
{
    auto registry = std::make_shared<InstrumentTypeRegistry>();
    auto type = std::make_unique<InstrumentType>();
    type->name = "TEST";
    type->createMetadata = [](Patch&, Patch::Metadata&) {};
    type->createVoice = [](int voiceIdx) -> std::unique_ptr<InstrumentVoice>
    { return std::make_unique<V>(voiceIdx); };
    registry->addInstrumentType(1, std::move(type));

    patch = std::make_shared<FakePatch>();
    auto inst = InstrumentImpl::create(1, registry);
    inst->assignPatch(patch);
    inst->setVoiceCount(voiceCount);
    return inst;
}

static void send(InstrumentImpl& inst, MidiEvent::Type type, int note, int velocity)
{
    MidiEvent e = { .type = type, .channel = 1, .data = {} };
    e.data.note.note = static_cast<uint8_t>(note);
    e.data.note.velocity = static_cast<uint8_t>(velocity);
    // The Tracker's MidiAdapter always passes sourceId 0 (core/synth/MidiAdapter.cpp).
    inst.onMidiEvent(e, MidiSource::Type::kExternalPort, 0);
}
static void on(InstrumentImpl& i, int note, int vel) { send(i, MidiEvent::Type::kNoteOn, note, vel); }
static void off(InstrumentImpl& i, int note) { send(i, MidiEvent::Type::kNoteOff, note, 0); }
