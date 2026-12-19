// SKAN's direct editor extends the ID 78 patch contract. Included in
// polysynth's private namespace after the shared parameter formatters.
namespace routed {
constexpr int kShimmer = 54, kFreeze = 55;
constexpr int kSavedSleep = 56, kDirect = 57;
constexpr int kTargets = skan::kDestinationCount - 1;
constexpr int kCount = kDirect + 4 * kTargets;
static_assert(kCount < 128);
enum class Id : int { First = 0, Last = kCount - 1 };
constexpr int kMode = static_cast<int>(SkanParamId::kTrigger);
inline bool isSlice(float v) { return skan::IsFinite(v) && v >= 1.5f; }
inline bool isSlice(const Patch& patch) { return isSlice(patch.getParamValue(kMode).value_or(1.0f)); }
constexpr int kReverb = 15;
constexpr int kLfo = 22;
constexpr int kEnv = 38;
constexpr int kStride = 8;
constexpr int kAmp = static_cast<int>(skan::Destination::Amp);
constexpr const char* destinations[] = {
    "Off", "Position", "Size", "Texture", "Pitch", "Density", "Fine",
    "Pos Random", "Size Random", "Pitch Random", "Jitter", "Stereo Spread",
    "Scan", "Cutoff", "Resonance", "Amp"
};
static_assert(std::size(destinations) == skan::kDestinationCount);
struct EffectControl {
    const char* name;
    float skan::Space::*field;
};
constexpr EffectControl effect[] = {
    {"Reverb Mix", &skan::Space::mix}, {"Decay", &skan::Space::decay},
    {"Tone", &skan::Space::tone}, {"Diffusion", &skan::Space::diffusion}
};

// The first four controls in each group have the original DSP units.
constexpr int original(int id) {
    if (id < kLfo) return id;
    const int group = (id - kLfo) / kStride;
    const int offset = (id - kLfo) % kStride;
    return (group < 2 ? 22 + 6 * group : 34 + 9 * (group - 2)) + offset;
}

#include "direct_controls.h"

Param describe(int id) {
    if (id == kSavedSleep) {
        // Old files end with CE's sleep flag. Refresh the bindings only after
        // all eight legacy assignments have been read in the load batch.
        Param p{};
        p.displayName = "Idle policy";
        p.minValue = 0;
        p.maxValue = 1;
        p.defaultValue = 1;
        p.invalidatesOtherMetadata = true;
        p.isEnum = true;
        return p;
    }
    if (id >= kDirect) {
        Param p{};
        p.displayName = depthLabel((id - kDirect) / kTargets, (id - kDirect) % kTargets + 1, false);
        p.minValue = -1;
        p.maxValue = 1;
        p.defaultValue = 0;
        p.valueFormatter = [id](const Patch& patch, float v) { return depthText(patch, id, v); };
        return p;
    }
    if (id == kShimmer || id == kFreeze) {
        Param p{};
        p.displayName = id == kFreeze ? "Freeze" : "Shimmer";
        p.defaultValue = 0;
        p.minValue = 0;
        p.maxValue = 1;
        p.isEnum = id == kFreeze;
        if (p.isEnum)
            p.valueFormatter = [](const Patch&, float v) -> std::string {
                return v >= 0.5f ? "Hold" : "Live";
            };
        else
            p.valueFormatter = sdk::createPercentFormatter();
        return p;
    }
    if (id >= kReverb && id < kReverb + 4) {
        const auto& control = effect[id - kReverb];
        Param p{};
        p.displayName = control.name;
        p.defaultValue = skan::Space{}.*control.field;
        p.minValue = 0;
        p.maxValue = 1;
        p.valueFormatter = sdk::createPercentFormatter();
        return p;
    }
    if (id == kMode) {
        auto p = definition(kMode);
        p.displayName = "Mode";
        p.maxValue = 2;
        p.invalidatesOtherMetadata = true;
        p.valueFormatter = [](const Patch&, float v) -> std::string {
            return isSlice(v) ? "Beat Slicer" : v < 0.5f ? "Grain Free" : "Grain Retrig";
        };
        return p;
    }
    if (id < kLfo) return definition(id);
    const int offset = (id - kLfo) % kStride;
    const int group = (id - kLfo) / kStride;
    if (offset < 4) {
        auto p = definition(original(id));
        if (group == 2) p.defaultValue = skan::kSpecs[15 + offset].initial;
        if (group >= 2 && offset != 2) {
            p.valueFormatter = [](const Patch&, float v) -> std::string {
                if (v < 1.f) return fmt::format("{:.0f} ms", v * 1000.f);
                return fmt::format("{:.2f} s", v);
            };
        }
        // In the second LFO, Sync is now at id 32, not 30.
        if (group < 2 && offset == 0) {
            p.valueFormatter = [id](const Patch& patch, float v) -> std::string {
                if (patch.getParamValue(id + 2).value_or(0) >= 0.5f)
                    return skan::kLfoDivisionNames[skan::LfoDivisionIndex(v)];
                return v < 10 ? fmt::format("{:.2f} Hz", v) : fmt::format("{:.1f} Hz", v);
            };
        }
        return p;
    }
    Param p{};
    const bool dest = offset % 2 == 0;
    const bool amp = group == 2 && offset < 6;
    p.displayName = fmt::format("{} {} {} {}", group < 2 ? "LFO" : "Env", group % 2 + 1,
                                dest ? "Dest" : "Depth", offset < 6 ? "A" : "B");
    p.minValue = dest ? 0 : -1;
    p.maxValue = dest ? skan::kDestinationCount - 1 : 1;
    p.defaultValue = amp ? (dest ? kAmp : 1) : 0;
    p.isEnum = dest;
    if (dest) {
        p.valueFormatter = [](const Patch& patch, float v) -> std::string {
            int target = toIndex(v, skan::kDestinationCount - 1);
            if (isSlice(patch)) {
                if (target == 1) return "Slice";
                if (target == 2) return "Gate";
                if (target == 5) return "Repeat";
                if (target == 3 || (target >= 7 && target <= 12))
                    return fmt::format("{} (grain)", destinations[target]);
            }
            return destinations[target];
        };
    } else {
        p.valueFormatter = [id](const Patch& patch, float v) -> std::string {
            return depthText(patch, id, v);
        };
    }
    return p;
}

inline void set(skan::Engine& engine, skan::Space& space, int id, float v) {
    if (id == kMode) {
        engine.SetSlicing(isSlice(v));
        v = isSlice(v) ? 1.f : v;
    }
    if (id == kFreeze || id == kShimmer) {
        if (!skan::IsFinite(v)) v = 0;
        if (id == kFreeze) space.freeze = v >= 0.5f;
        else space.shimmer = skan::Clamp(v, 0, 1);
        return;
    }
    if (id >= kReverb && id < kReverb + 4) {
        const auto field = effect[id - kReverb].field;
        space.*field = skan::IsFinite(v) ? skan::Clamp(v, 0, 1) : skan::Space{}.*field;
        return;
    }
    if (id >= kEnv && id < kEnv + 4 && !skan::IsFinite(v))
        v = skan::kSpecs[15 + id - kEnv].initial;
    skan::ApplyParam(engine.params, skan::kSpecs[original(id)], v);
}
} // namespace routed
