#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"
#include "engine.h"

namespace polysynth {
enum class RiftId : int { First = 0, Last = rift::count-1 };
}

// CE's default enum reflection stops at 127. CustomSynthVoice sizes its
// parameter handler array from this trait, not from the patch metadata.
template<> struct enumutil::EnumMax<polysynth::RiftId> {
    static constexpr int value = static_cast<int>(polysynth::RiftId::Last);
};

namespace polysynth {
class RiftVoice : public sdk::CustomSynthVoice<RiftVoice,RiftId> {
public:
    explicit RiftVoice(int index=0) : engine(index) { playMode=PlayMode::kLegato; }
    bool isActive() final { return engine.active(); }
    void reset() final {
        engine.reset(); heldNotes.clear(); lastNote=std::nullopt;
        pitchBendSemitones=0; graph.fill(0);
    }
    void onNoteOn(const InstrumentVoiceContext&, note_t note, float velocity, bool legato) final {
        engine.start(note,velocity,legato);
    }
    void onNoteOff(const InstrumentVoiceContext&, note_t) final { engine.stop(); }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, AudioBufferStereoRef out) final {
        static_assert(kAudioBufferSize%rift::quantum==0 && sdk::kSampleRate==rift::rate);
        rift::UserTable users[2]{};
        const auto* patch=getPatch();
        for (int i=0; i<2; ++i) {
            if (!patch || engine.p[i ? rift::TableB : rift::TableA]!=rift::userTableId) continue;
            const auto* s=patch->getSample(i);
            if (s && s->ready && s->format.channels==1)
                users[i]={s->data.data(),unsigned(s->data.size())};
        }
        engine.render(out[0].data(),out[1].data(),kAudioBufferSize,users,pitchBendSemitones,ctx.tempo);
        for (size_t i=0; i<graph.size(); ++i) graph[i]=.5f*(out[0][i]+out[1][i]);
    }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, std::optional<AudioBufferStereoRef>,
                          AudioBufferStereoRef out, std::span<AudioBufferRef>) final {
        renderVoiceAudio(ctx,out);
    }
    void renderGraph(std::span<float> points) final {
        for (size_t i=0; i<points.size(); ++i) points[i]=graph[i*graph.size()/points.size()];
    }
    static void createMetadata(const Patch&, Patch::Metadata& meta) {
        using namespace rift;
        using Element=sdk::EditorElement;
        static_assert(decltype(paramHandlers)::static_capacity == count);
        if (paramHandlers.empty()) {
            paramHandlers.resize(count);
            bind(std::make_index_sequence<count>{});
        }
        meta.outputChannels=Patch::Metadata::OutputChannels::kStereo;
        meta.maxVoices=RIFT_MAX_VOICES;
        meta.params.resize(count);
        for (int i=0; i<count; ++i) {
            auto& param=meta.params[i];
            if (i==RandomTrigger) {
                param.displayName="Rand Trig";
                param.isEnum=true;
                param.minValue=0; param.maxValue=1; param.defaultValue=1;
                param.valueFormatter=[](const Patch&,float x)->std::string { return x>=.5f ? "Note" : "Gate"; };
                continue;
            }
            if (i>=Matrix && i<SmoothTrigger) {
                constexpr const char* source[]={"E1","E2","L1","L2","VxE1","VxE2","Rand"};
                const bool extra = i>=expression;
                const auto& target=targets[extra ? (i-expression)/3 : (i-Matrix)/4];
                const int s=extra ? 4+(i-expression)%3 : (i-Matrix)%4;
                param.displayName=fmt::format("{} > {}",source[s],specs[target.id].name);
                param.minValue=-1; param.maxValue=1; param.defaultValue=extra ? 0.f : target.depth[s];
                param.valueFormatter=[](const Patch&,float x){ return fmt::format("{:.1f}%",100*x); };
                continue;
            }
            const auto spec=i>=SmoothTrigger ? routeSpec(i) : specs[i];
            if (i>=Routes) param.displayName=fmt::format("R{} {}",1+(i-Routes)/3,spec.name);
            else param.displayName=spec.name;
            param.minValue=spec.low;
            param.maxValue=spec.high; param.defaultValue=spec.initial;
            param.isEnum=spec.unit==Unit::Choice;
            if (spec.unit==Unit::Seconds || spec.unit==Unit::Hertz)
                param.editCurve=sdk::Param::Curve::kExponential;
            param.valueFormatter=[i](const Patch& patch,float x)->std::string {
                const auto d=i>=SmoothTrigger ? routeSpec(i) : specs[i];
                x=skan::IsFinite(x) ? Clamp(x,d.low,d.high) : d.initial;
                if (i==CutA || i==CutB || i==SlopeA || i==SlopeB) {
                    const int first=(i==CutA || i==SlopeA) ? TypeA : TypeB;
                    const float mode=patch.getParamValue(first).value_or(0);
                    if (i==first+4) {
                        if (mode==Vowel) return x>=.5f ? "3 bands" : "2 bands";
                        if (mode==Phaser) return x>=.5f ? "4 notches" : "2 notches";
                        if (mode==CombPlus || mode==CombMinus) return x>=.5f ? "Dark" : "Bright";
                    } else if (mode==Vowel) {
                        constexpr const char* vowel[]={"U","O","A","E","I"};
                        const int j=int(4*x);
                        if (j==4 || 4*x==j) return vowel[j];
                        return fmt::format("{}>{} {:.0f}%",vowel[j],vowel[j+1],100*(4*x-j));
                    }
                }
                if (d.labels) return d.labels[int(x+.5f)];
                if (d.unit==Unit::Choice) return destinationName(int(x+.5f));
                if (d.unit==Unit::Samples) return fmt::format("{} smp",int(x+.5f));
                if (d.unit==Unit::Semis) return fmt::format("{:.2f} st",x);
                if (d.unit==Unit::Seconds) return fmt::format("{:.0f} ms",x*1000);
                if (d.unit==Unit::Hertz) return fmt::format("{:.2f} Hz",x);
                if (i==CutA || i==CutB) return fmt::format("{:.0f} Hz",35*skan::FastPow2(x*8.9f));
                return fmt::format("{:.1f}%",100*x);
            };
        }
        auto page=[&](const char* name,int first,int end,int slot=-1) {
            std::vector<Element> rows;
            for (int i=first; i<end; ++i) {
                rows.push_back({.type=Element::Type::kParam,.id=i});
                const int target=targetIndex(i);
                if (target>=0) for (int s=0; s<7; ++s)
                    rows.push_back({.type=Element::Type::kParam,.id=sendId(target,s)});
                if (i==Legato) rows.push_back({.type=Element::Type::kParam,.id=RandomTrigger});
            }
            if (slot>=0) {
                meta.sampleSlots.push_back({.displayName=slot ? "B WAV" : "A WAV",
                    .type=Patch::Metadata::SampleSlot::Type::kWaveTable,
                    .section=slot,.subsection=0,.defaultSamplePath=""});
                rows.push_back({.type=Element::Type::kSampleSlot,.id=slot});
            }
            meta.layoutFlat.sections.push_back({.name=name,.shortName=name,.elements=rows});
            meta.layout33.sections.push_back({.name=name,.shortName=name,
                .subsections={{.name=name,.elements=rows}}});
        };
        page("Osc A",TableA,TableB,0); page("Osc B",TableB,CrossMode,1);
        page("Rift",CrossMode,Mix); page("Filters",TypeA,Mode); page("Routes",SmoothTrigger,count);
        page("Mixer",Mix,TypeA); page("ENVs",Attack,L1Wave);
        page("Clocks",L1Wave,Volume); page("Voice",Volume,Matrix);
        // Stack controls share the voice tile, after the note settings.
        for (int i=Mode; i<Attack; ++i) {
            const Element row{.type=Element::Type::kParam,.id=i};
            meta.layoutFlat.sections.back().elements.push_back(row);
            meta.layout33.sections.back().subsections[0].elements.push_back(row);
        }
        meta.layout23=meta.layoutFlat;
        meta.initDefaultMacros=[](auto& m) {
            m[0]={.displayName="Scan",.modifiers={{PosA,1.f},{PosB,-.8f}},.bipolar=true};
            m[1]={.displayName="Bite",.modifiers={{ShapeA,.72f},{EdgeA,.51f},{ShapeB,.42f}}};
            m[2]={.displayName="Rift",.modifiers={{Cross,.36f},{Return,.22f},{Wet,.54f},{Feedback,.12f}}};
            m[3]={.displayName="Tone",.modifiers={{CutA,.96f},{CutB,-.65f}},.bipolar=true};
            m[4]={.displayName="Motion",.modifiers={{Motion,1.f}},.bipolar=true};
            m[5]={.displayName="Skew",.modifiers={{TuneB,.25f},{Mix,.52f},{Spread,.66f}},.bipolar=true};
            m[static_cast<int>(Patch::SystemMacroId::kPressure)] =
                {.displayName="Pressure",.modifiers={{PosB,-.38f},{Cross,.21f},{DriveA,.47f}}};
        };
    }
private:
    template<size_t... I> static void bind(std::index_sequence<I...>) {
        ((paramHandlers[I]=[](RiftVoice& v,Patch::optional_paramvalue_t x){ v.engine.p.set(I,*x); }),...);
    }
    rift::Engine engine;
    std::array<float,kAudioBufferSize> graph{};
};
} // namespace polysynth
PSYN_REGISTER_CPP_VOICE(polysynth::RiftVoice)
