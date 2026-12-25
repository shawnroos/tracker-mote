#pragma once
#include "oscillator.h"

namespace rift {
// One independent network per unison pair. Nothing crosses note or channel ownership.
enum class Coupling { Off, XFM, ThroughZero, Phase, Scan };
enum class Lock { Off, Hard, Soft, Reverse, Zero, Threshold };
enum class Operator { Mix, Ring, Xor, And, Or, Min, Max, Difference, Compare, Modulo, Fold, Splice };

inline float combine(Operator op, float x, float y) {
    switch (op) {
    case Operator::Mix: return .5f*(x+y);
    case Operator::Ring: return 2*x*y;
    case Operator::Xor:
    case Operator::And:
    case Operator::Or: {
        // Signed 12-bit codes; only the logic branch quantizes the inputs.
        const int a=int(Clamp(x,-1,1)*2047), b=int(Clamp(y,-1,1)*2047);
        const int bits = op==Operator::Xor ? a^b : op==Operator::And ? a&b : a|b;
        return bits*(1.f/2048);
    }
    case Operator::Min: return x<y ? x : y;
    case Operator::Max: return x>y ? x : y;
    case Operator::Difference: return Abs(x-y);
    case Operator::Compare: return x>y ? .65f : -.65f;
    case Operator::Modulo: {
        const float span=.08f+.92f*Abs(y);
        return (2*wrap(.5f*x/span+.5f)-1)*span;
    }
    case Operator::Fold: {
        const float span=.12f+.88f*Abs(y);
        return (1-4*Abs(wrap(.25f*(x/span+1))-.5f))*span;
    }
    case Operator::Splice: return y>=0 ? x : y;
    }
    return x;
}

struct Interaction {
    Coupling mode;
    Lock sync;
    Operator op;
    float syncSet;
    int delay;
};

struct Link {
    static constexpr unsigned capacity=64*oscFactor;
    float history[capacity]{};
    unsigned cursor=0, valid=0;
    float lastA=0, lastB=0;
    bool reverse=false;

    void restart() {
        valid=cursor=0;
        lastA=lastB=0;
        reverse=false;
    }
    float delayed(unsigned lag) const {
        return lag<=valid ? history[(cursor-lag)&(capacity-1)] : 0;
    }
    float returnSignal() const {
        if constexpr (oscFactor==1) return lastA;
        return delayed(oscFactor);
    }
    void store(float x, float y) {
        history[cursor]=lastA=x;
        lastB=y;
        cursor=(cursor+1)&(capacity-1);
        if (valid<capacity) ++valid;
    }
    void synchronize(Oscillator& a, const Interaction& link, bool cycle, float y) {
        const float set=link.syncSet;
        switch (link.sync) {
        case Lock::Off: break;
        case Lock::Hard: if (cycle) a.phase=wrap(set); break;
        case Lock::Soft:
            if (cycle) a.phase=wrap(a.phase + (a.phase>.5f ? 1-a.phase : -a.phase)*set);
            break;
        case Lock::Reverse: if (cycle) reverse=!reverse; break;
        case Lock::Zero: if (lastB<0 && y>=0) a.phase=wrap(set); break;
        case Lock::Threshold: {
            const float threshold=1.8f*set-.9f;
            if (lastB<threshold && y>=threshold) a.phase=0;
            break;
        }
        }
    }
};

inline float bipolarRange(float x, float knee, float extraSlope) {
    const float magnitude = extend(Abs(x),knee,extraSlope);
    return x < 0 ? -magnitude : magnitude;
}

inline float couplingRange(Coupling mode, float x) {
    // Exponential FM needs less travel than linear through-zero, phase or scan.
    if (mode==Coupling::Off) return 0;
    return bipolarRange(x,.2f,mode==Coupling::XFM ? 1.25f : 2.5f);
}

inline float feedbackRange(float x) {
    return bipolarRange(x,.06f,2.6f);
}

struct Bend {
    float speed=1, phase=0, scan=0;
    Bend(Coupling mode, float input) {
        switch (mode) {
        case Coupling::Off: break;
        case Coupling::XFM: speed=skan::FastPow2(4*input); break;
        case Coupling::ThroughZero: speed=1+8*input; break;
        case Coupling::Phase: phase=1.75f*input; break;
        case Coupling::Scan: scan=input; break;
        }
    }
};
} // namespace rift
