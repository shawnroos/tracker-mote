#pragma once
#include <cstddef>
#include "../src/dsp/util.h"

namespace rift {
using skan::Clamp;
using skan::Abs;
using skan::SemitonesToRatio;
constexpr float rate = 44100.f;
// Only the oscillator pair runs faster. Patch units, tables and the host stay at 44.1 kHz.
#ifndef RIFT_OS
#define RIFT_OS 1
#endif
constexpr int oscFactor = RIFT_OS;
static_assert(oscFactor==1 || oscFactor==2 || oscFactor==4);
constexpr int quantum = 32;
struct Level { int offset, length, limit; };
#include "waves.inc"

enum Param {
    TableA, PosA, FxA, ShapeA, EdgeA, TuneA, PanA, SizeA,
    TableB, PosB, FxB, ShapeB, EdgeB, TuneB, PanB, SizeB,
    CrossMode, Cross, Return, Sync, SyncSet, Combine, Wet, Feedback, Delay,
    Mix, Sub, Tone, Octave, Route,
    TypeA, CutA, ResA, DriveA, SlopeA,
    TypeB, CutB, ResB, DriveB, SlopeB,
    Mode, Copies, Spread, Width,
    Attack, Decay, Sustain, Release,
    E1Attack, E1Decay, E1Sustain, E1Release, E1Loop,
    E2Attack, E2Decay, E2Sustain, E2Release, E2Loop,
    L1Wave, L1Rate, L1Clock, L1Retrig, L2Wave, L2Rate, L2Clock, L2Retrig,
    Volume, Motion, Pitch, Glide, Legato, Velocity, KeyTrack,
    Matrix
};
enum class Unit { Percent, Semis, Seconds, Hertz, Samples, Choice };
struct Spec {
    const char* name;
    float initial, low = 0, high = 1;
    Unit unit = Unit::Percent;
    const char* const* labels = nullptr;
};
constexpr const char* effects[] = {"Off", "FM", "Classic", "Modern"};
constexpr const char* sizes[] = {"128", "256", "512", "1024", "2048"};
constexpr const char* couplings[] = {"Off", "XFM", "TZFM", "XPM", "XWT"};
constexpr const char* syncs[] = {"Off", "Hard", "Soft", "Reverse", "Zero", "Threshold"};
constexpr const char* operators[] = {"Mix", "Ring", "XOR", "AND", "OR", "Min", "Max",
    "Diff", "Compare", "Modulo", "Fold", "Splice"};
constexpr const char* routes[] = {"Split", "Serial", "Parallel"};
enum FilterType { Ladder=5, CombPlus, CombMinus, Vowel, Phaser };
constexpr const char* filters[] = {"Bypass", "Low pass", "Band pass", "High pass", "Notch",
                                   "Ladder", "Comb+", "Comb-", "Vowel", "Phaser"};
constexpr const char* slopes[] = {"12 dB", "24 dB"};
constexpr const char* octaves[] = {"-1", "-2"};
constexpr const char* modes[] = {"Off", "Classic", "Shimmer", "Noise", "Phase", "Position", "Random"};
constexpr const char* counts[] = {"2", "3"};
constexpr const char* switches[] = {"Off", "On"};
constexpr const char* shapes[] = {"Sine", "Triangle", "Saw", "Square", "Hold"};
constexpr const char* clockNames[] = {"Free", "1/1", "1/2", "1/4", "1/8", "1/8T", "1/16", "1/16T", "1/32", "1/64"};
constexpr float ratios[] = {0,.25f,.5f,1,2,3,4,6,8,16};
template<std::size_t N>
constexpr Spec choice(const char* name, int initial, const char* const (&names)[N]) {
    return {name, float(initial), 0, float(N-1), Unit::Choice, names};
}
constexpr Spec seconds(const char* name, float value) {
    return {name,value,.001f,4.f,Unit::Seconds};
}
constexpr Spec specs[] = {
    choice("A Table",0,tableNames), {"A Scan",.12f}, choice("A FX",3,effects),
    {"A Shape",.23f},{"A Edge",.13f},{"A Tune",0,-36,36,Unit::Semis},{"A Pan",-.22f,-1,1},
    choice("A Frame",3,sizes),
    choice("B Table",1,tableNames), {"B Scan",.67f}, choice("B FX",1,effects),
    {"B Shape",.18f},{"B Edge",.75f},{"B Tune",12,-36,36,Unit::Semis},{"B Pan",.34f,-1,1},
    choice("B Frame",3,sizes),
    choice("Cross",4,couplings),{"B to A",.16f,-1,1},{"A to B",.09f,-1,1},
    choice("Sync",0,syncs),{"Sync Set",.5f},choice("Combine",1,operators),{"Wet",.08f},
    {"Feedback",.035f,-1,1},{"Delay",5,1,64,Unit::Samples},
    {"Balance",.31f},{"Sub",.33f},{"Sub Tone",.14f},
    choice("Sub Oct",0,octaves),choice("Routing",0,routes),
    choice("A Filter",1,filters), {"A Cut",.59f},{"A Res",.42f},{"A Drive",.15f},choice("A Slope",0,slopes),
    choice("B Filter",2,filters), {"B Cut",.72f},{"B Res",.30f},{"B Drive",.12f},choice("B Slope",0,slopes),
    choice("Unison",0,modes),choice("Copies",0,counts),{"Spread",.27f},{"Width",.72f},
    seconds("Attack",.002f),seconds("Decay",.16f),{"Sustain",.49f},seconds("Release",.09f),
    seconds("E1 Attack",.003f),seconds("E1 Decay",.14f),{"E1 Sustain",.04f},seconds("E1 Release",.065f),choice("E1 Loop",0,switches),
    seconds("E2 Attack",.035f),seconds("E2 Decay",.068f),{"E2 Sustain",0},seconds("E2 Release",.021f),choice("E2 Loop",1,switches),
    choice("L1 Wave",1,shapes),{"L1 Hz",5,.05f,80,Unit::Hertz},choice("L1 Clock",4,clockNames),choice("L1 Retrig",1,switches),
    choice("L2 Wave",4,shapes),{"L2 Hz",18,.05f,80,Unit::Hertz},choice("L2 Clock",7,clockNames),choice("L2 Retrig",1,switches),
    {"Volume",.72f},{"Motion",.78f},{"Pitch",0,-24,24,Unit::Semis},seconds("Glide",.036f),
    choice("Legato",0,switches),{"Velocity",.72f},{"Key Track",.26f,-1,1}
};
static_assert(sizeof specs / sizeof *specs == Matrix);
struct Target { Param id; float range; float depth[4]; };
constexpr Target targets[] = {
    {PosA,1,{.78f,0,.13f,0}}, {ShapeA,1,{0,.34f,0,0}}, {EdgeA,1,{.24f,0,0,0}},
    {PosB,1,{-.49f,0,0,.18f}}, {ShapeB,1,{}}, {EdgeB,1,{}},
    {Mix,1,{}}, {Cross,1,{0,0,0,.08f}}, {Return,1,{}}, {Wet,1,{}},
    {CutA,1,{.45f,0,0,0}}, {CutB,1,{0,.22f,0,0}}, {Pitch,24,{}}
};
constexpr int targetCount = sizeof targets / sizeof *targets;
// Keep the 0.2 matrix IDs. CE appended Voice Sleep at 125; its old 0/1
// is safe as a trigger preference, never as a nonzero modulation depth.
constexpr int RandomTrigger = Matrix + 4*targetCount;
static_assert(RandomTrigger == 125);
constexpr int expression = RandomTrigger + 1;
// CE appended Voice Sleep at 165 in 0.6. Both possible values are inert
// trigger preferences until a slot actually uses Smooth.
constexpr int SmoothTrigger = expression + 3*targetCount;
static_assert(SmoothTrigger==165);
constexpr int SmoothRate=SmoothTrigger+1, Routes=SmoothRate+1, slots=8;
constexpr int slotId(int slot) { return Routes+3*slot; }
constexpr int count=slotId(slots);
constexpr const char* routeSources[]={"Off","E1","E2","L1","L2","VxE1","VxE2","Rand","Smooth","Velocity"};
constexpr const char* triggerNames[]={"Gate","Note"};

// The first destinations use the existing matrix columns. Additional knob
// targets share the actual editor ranges, not a second set of limits.
struct KnobTarget { Param id; float span; };
constexpr KnobTarget extraKnobs[]={
    {Feedback,1},{Delay,63},{TuneA,24},{TuneB,24},
    {ResA,1},{DriveA,1},{ResB,1},{DriveB,1}
};
constexpr int extraCount=sizeof(extraKnobs)/sizeof(*extraKnobs);
constexpr int ampDest=targetCount+extraCount;
constexpr int rateDest=ampDest+1, levelDest=rateDest+2, depthDest=levelDest+2;
constexpr int destinationCount=depthDest+slots;
constexpr const char* specialDestinations[]={"Amp","L1 Rate","L2 Rate","L1 Level","L2 Level",
    "Depth 1","Depth 2","Depth 3","Depth 4","Depth 5","Depth 6","Depth 7","Depth 8"};
static_assert(sizeof(specialDestinations)/sizeof(*specialDestinations)==destinationCount-ampDest);
constexpr const char* destinationName(int d) {
    if (d<targetCount) return specs[targets[d].id].name;
    if (d<ampDest) return specs[extraKnobs[d-targetCount].id].name;
    return specialDestinations[d-ampDest];
}
constexpr Spec routeSpec(int i) {
    if (i==SmoothTrigger) return choice("Smooth Trig",1,triggerNames);
    if (i==SmoothRate) return {"Smooth Hz",1.5f,.05f,40,Unit::Hertz};
    switch ((i-Routes)%3) {
    case 0: return choice("Source",0,routeSources);
    case 1: return {"Dest",0,0,destinationCount-1,Unit::Choice};
    default: return {"Depth",0,-1,1};
    }
}
constexpr int sendId(int target, int source) {
    return source < 4 ? Matrix + 4*target + source : expression + 3*target + source-4;
}
constexpr int targetIndex(int param) {
    for (int t=0; t<targetCount; ++t)
        if (targets[t].id == param) return t;
    return -1;
}
struct Controls {
    float v[count]{};
    unsigned activeRoutes=0;
    Controls() {
        for (int i=SmoothTrigger;i<count;++i) v[i]=routeSpec(i).initial;
        v[RandomTrigger] = 1;
        for (int i=0; i<Matrix; ++i) v[i] = specs[i].initial;
        for (int t=0; t<targetCount; ++t)
            for (int s=0; s<4; ++s) v[Matrix+4*t+s] = targets[t].depth[s];
    }
    void set(int i, float x) {
        if (i<0 || i>=count || !skan::IsFinite(x)) return;
        if (i==RandomTrigger) { v[i] = x>=.5f; return; }
        if (i>=Matrix && i<SmoothTrigger) { v[i] = Clamp(x,-1,1); return; }
        const auto spec = i>=SmoothTrigger ? routeSpec(i) : specs[i];
        x = Clamp(x,spec.low,spec.high);
        v[i] = spec.unit==Unit::Choice ? float(int(x+.5f)) : x;
        if (i>=Routes && (i-Routes)%3==0) {
            const unsigned bit=1u<<((i-Routes)/3);
            activeRoutes = v[i] ? activeRoutes|bit : activeRoutes&~bit;
        }
    }
    float operator[](int id) const { return v[id]; }
};
} // namespace rift
