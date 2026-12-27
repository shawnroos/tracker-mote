// SKAN extends the ID 78 A/B host contract, not a second copy of it.
namespace direct {
using namespace routed;
constexpr int kSavedSleep = routed::kCount;
constexpr int kDirect = kSavedSleep + 1;
constexpr int kTargets = skan::kDestinationCount - 1;
constexpr int kCount = kDirect + 4 * kTargets;
static_assert(kCount < 128);
enum class Id : int { First = 0, Last = kCount - 1 };
constexpr int kMode = static_cast<int>(SkanParamId::kTrigger);
inline bool isSlice(float v) { return skan::IsFinite(v) && v >= 1.5f; }
inline bool isSlice(const Patch& patch) { return isSlice(patch.getParamValue(kMode).value_or(1.0f)); }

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
    if (id == kMode) {
        auto p = definition(kMode);
        p.displayName = "Mode";
        p.maxValue = 2;
        p.invalidatesOtherMetadata = true;
        p.valueFormatter = [](const Patch&, float v) -> std::string {
            return isSlice(v) ? "Slicer" : v < 0.5f ? "Free" : "Retrig";
        };
        return p;
    }
    auto p = routed::describe(id);
    if (id < kLfo || id >= kShimmer) return p;
    const int offset = (id - kLfo) % kStride;
    const int group = (id - kLfo) / kStride;
    if (offset < 4) {
        constexpr const char* fields[] = {"Rate", "Wave", "Sync", "Retrig", "Attack", "Decay", "Sustain", "Release"};
        p.displayName = fmt::format("{} {}", group % 2 + 1, fields[(group < 2 ? 0 : 4) + offset]);
        if (group >= 2 && offset != 2) {
            p.valueFormatter = [](const Patch&, float v) -> std::string {
                if (v < 1.f) return fmt::format("{:.0f} ms", v * 1000.f);
                return fmt::format("{:.2f} s", v);
            };
        }
        return p;
    }
    // Old A/B route IDs remain assignable even when they have no row.
    p.displayName = fmt::format("{} {} {}{}", group < 2 ? "Lfo" : "Env", group % 2 + 1,
                                offset < 6 ? "A" : "B", p.isEnum ? "> Dest" : "% Depth");
    if (p.isEnum) {
        p.valueFormatter = [](const Patch& patch, float v) -> std::string {
            const int target = toIndex(v, kTargets);
            const bool slice = isSlice(patch);
            const auto dest = static_cast<skan::Destination>(target);
            if (slice && (dest == skan::Destination::Texture ||
                          (dest >= skan::Destination::PosRandom && dest <= skan::Destination::Scan)))
                return fmt::format("{} (grain)", destinations[target]);
            return targetName(target, slice);
        };
    } else {
        p.valueFormatter = [id](const Patch& patch, float v) -> std::string {
            return depthText(patch, id, v);
        };
    }
    return p;
}

template<int Id>
void apply(skan::Engine& engine, skan::Space& space, DirectRouting& routing,
           Patch* patch, float value) {
    if constexpr (Id >= kSavedSleep || (Id >= kLfo && Id < kShimmer &&
                                         (Id - kLfo) % kStride >= 4)) {
        routing.apply(engine, patch, Id, value);
    } else {
        if constexpr (Id == kMode) {
            engine.SetSlicing(isSlice(value));
            if (isSlice(value)) value = 1.f;
        }
        routed::set(engine, space, Id, value);
    }
}
} // namespace direct
