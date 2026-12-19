// Mote 0.3 host contract. Included in polysynth's private namespace, after
// the classic formatters. The new engine ID isolates this positional layout.
namespace routed {
constexpr int kShimmer = 54, kFreeze = 55, kCount = 56;
enum class Id : int { First = 0, Last = kCount - 1 };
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

Param describe(int id) {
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
    if (id < kLfo) return definition(id);
    const int offset = (id - kLfo) % kStride;
    const int group = (id - kLfo) / kStride;
    if (offset < 4) {
        auto p = definition(original(id));
        if (group == 2) p.defaultValue = skan::kSpecs[15 + offset].initial;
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
        p.valueFormatter = [](const Patch&, float v) {
            return std::string(destinations[toIndex(v, skan::kDestinationCount - 1)]);
        };
    } else {
        p.valueFormatter = [id](const Patch& patch, float v) -> std::string {
            int target = toIndex(patch.getParamValue(id - 1).value_or(0), skan::kDestinationCount - 1);
            return formatDepth(v, target == static_cast<int>(skan::Destination::Pitch));
        };
    }
    return p;
}

inline void set(skan::Engine& engine, skan::Space& space, int id, float v) {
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
    const int offset = (id - kLfo) % kStride;
    if (id < kLfo || offset < 4) {
        if (id >= kEnv && id < kEnv + 4 && !skan::IsFinite(v))
            v = skan::kSpecs[15 + offset].initial;
        skan::ApplyParam(engine.params, skan::kSpecs[original(id)], v);
        return;
    }
    const int group = (id - kLfo) / kStride;
    auto& route = engine.router.routing.sends[group][(offset - 4) / 2];
    if (!skan::IsFinite(v)) v = group == 2 && offset < 6 ? (offset == 4 ? kAmp : 1) : 0;
    if (offset % 2 == 0)
        route.destination = static_cast<skan::Destination>(toIndex(v, skan::kDestinationCount - 1));
    else
        route.depth = skan::Clamp(v, -1, 1);
}
} // namespace routed
