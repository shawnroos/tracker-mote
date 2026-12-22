#pragma once

namespace bow {
enum Control { Pressure, Speed, Position, Rosin, Attack, Release, Vibrato, Rate,
               Size, Body, Damping, Volume, Model, String, Bowing, Sympathy,
               Width, Chorus, Tape, Tremolo, Variation,
               Division, Pump, Comp, Wear, Rotor,
               Lfo1Retrig, Lfo1Wave, Lfo1Rate, Lfo1Hz, Lfo1Polarity,
               Lfo2Retrig, Lfo2Wave, Lfo2Rate, Lfo2Hz, Lfo2Polarity,
               Env1Wave, Env1Loop, Env1Attack, Env1Decay, Env1Sustain, Env1Release, Env1Time, Env1Rate,
               Env2Wave, Env2Loop, Env2Attack, Env2Decay, Env2Sustain, Env2Release, Env2Time, Env2Rate,
               Pitch, Stiffness, Flex, Tilt, Finger, Point, Matrix };
// Order is also the patch wire order. Append new destinations, never reorder.
#define BOW_DESTINATIONS(X) \
    X(Pressure, "Pressure") X(Speed, "Speed") X(Position, "Position") X(Rosin, "Rosin") \
    X(Vibrato, "Vibrato") X(Rate, "Vib Rate") X(Size, "Size") X(Body, "Body") \
    X(Damping, "Damping") X(Volume, "Volume") X(Sympathy, "Sympathy") X(Pitch, "Pitch") \
    X(Stiffness, "Stiffness") X(Flex, "Flex") X(Tilt, "Tilt") X(Finger, "Finger") X(Point, "Point")
#define BOW_ID(id, label) id,
constexpr Control destinations[] = { BOW_DESTINATIONS(BOW_ID) };
#undef BOW_ID
constexpr int destinationCount = sizeof(destinations)/sizeof(Control);
constexpr int sources = 4;
constexpr int Count = Matrix + sources * destinationCount;
static_assert(Count < 127 && Lfo1Retrig == 26);
constexpr int depthId(int id) {
    for (int i = 0; i < destinationCount; ++i)
        if (destinations[i] == id) return Matrix + sources * i;
    return -1;
}

constexpr const char* waveNames[] = {
    "ADSR", "AD", "AR", "Sine", "Triangle", "Saw Up", "Saw Down", "Square", "Sample & Hold"
};
struct Cycle { const char* label; float steps; };
constexpr Cycle cycles[] = {
    {"Free", 0}, {"512 steps",512}, {"384 steps",384}, {"256 steps",256}, {"192 steps",192},
    {"128 steps",128}, {"96 steps",96}, {"64 steps",64}, {"48 steps",48}, {"32 steps",32},
    {"24 steps",24}, {"16 steps",16}, {"12 steps",12}, {"8 steps",8}, {"6 steps",6},
    {"4 steps",4}, {"3 steps",3}, {"2 steps",2}, {"3/2 step",1.5f}, {"1 step",1},
    {"3/4 step",.75f}, {"1/2 step",.5f}
};
constexpr float lastRate = sizeof(cycles)/sizeof(Cycle) - 1;

struct Spec { const char* name; float initial, min = 0, max = 1; };
constexpr Spec controls[] = {
    {"Pressure", .44f}, {"Speed", .56f}, {"Position", .27f}, {"Rosin", .21f},
    {"Attack", .085f, .003f, .85f}, {"Release", .35f, .025f, 2.5f},
    {"Vibrato", .21f}, {"Vib Rate", 5.3f, 1, 10}, {"Size", .5f},
    {"Body", .94f}, {"Damping", .4f}, {"Volume", .72f},
    {"Instrument", 1, 1, 5}, {"String", 0, 0, 4}, {"Bowing", 0, 0, PizzMute}, {"Sympathy", .38f},
    // Old patches may store Voice Sleep (0 or 1) at index 16. Both
    // resolve to the original stereo image with no processing.
    {"Width", 1, 1, 3}, {"Chorus", 0}, {"Tape", 0}, {"Tremolo", 0},
    {"Variation", 1},
    // v8 Voice Sleep (0/1) maps to a quarter note, never to wet gain.
    {"Division", 1, 1, 5}, {"Pump", 0}, {"Comp", 0}, {"Wear", 0}, {"Rotor", 0},
    // v10 Voice Sleep becomes LFO 1 Retrig. No routes are enabled by default.
    {"LFO 1 Retrig",1}, {"LFO 1 Wave",0,0,5}, {"LFO 1 Rate",13,0,lastRate},
    {"LFO 1 Hz",.5f,.02f,20}, {"LFO 1 Polarity",1},
    {"LFO 2 Retrig",1}, {"LFO 2 Wave",1,0,5}, {"LFO 2 Rate",11,0,lastRate},
    {"LFO 2 Hz",.23f,.02f,20}, {"LFO 2 Polarity",1},
    {"Env 1 Wave",0,0,8}, {"Env 1 Loop",0}, {"Env 1 Attack",.035f,.003f,8},
    {"Env 1 Decay",.32f,.003f,8}, {"Env 1 Sustain",.5f}, {"Env 1 Release",.2f,.003f,8},
    {"Env 1 Duration",1,.03f,16}, {"Env 1 Rate",0,0,lastRate},
    {"Env 2 Wave",1,0,8}, {"Env 2 Loop",0}, {"Env 2 Attack",.015f,.003f,8},
    {"Env 2 Decay",.28f,.003f,8}, {"Env 2 Sustain",.35f}, {"Env 2 Release",.13f,.003f,8},
    {"Env 2 Duration",2,.03f,16}, {"Env 2 Rate",0,0,lastRate},
    {"Pitch",0,-12,12}, {"Stiffness",0}, {"Flex",0}, {"Tilt",0}, {"Finger",0}, {"Point",.333333f,.05f,.5f},
#define BOW_AMOUNTS(id, label) \
    {"Env 1 > " label,0,-1,1}, {"Env 2 > " label,0,-1,1}, \
    {"LFO 1 > " label,0,-1,1}, {"LFO 2 > " label,0,-1,1},
    BOW_DESTINATIONS(BOW_AMOUNTS)
#undef BOW_AMOUNTS
#undef BOW_DESTINATIONS
};
static_assert(sizeof(controls) / sizeof(Spec) == Count);

} // namespace bow
