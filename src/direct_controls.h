// Inside direct. Preserve the saved A/B depths as the actual knobs on their
// original destinations, so old macros keep targeting the same parameter IDs.
// Additional destinations get zero-initialized slots after the old patch.
constexpr int directId(int group, int target) {
    return kDirect + group * kTargets + target - 1;
}
constexpr int oldId(int group, int slot) { return kLfo + group * kStride + 4 + slot * 2; }
inline int binding(const Patch& patch, int id) {
    const float raw = patch.getParamValue(id).value_or(id == oldId(2,0) ? kAmp : 0);
    return skan::IsFinite(raw) ? toIndex(raw, kTargets) : 0;
}
inline int sourceGroup(int id) {
    return id >= kDirect ? (id - kDirect) / kTargets : (id - kLfo) / kStride;
}
inline const char* targetName(int target, bool slice) {
    if (slice) {
        switch (static_cast<skan::Destination>(target)) {
            case skan::Destination::Position: return "Slice";
            case skan::Destination::Size: return "Gate";
            case skan::Destination::Density: return "Repeat";
            default: break;
        }
    }
    return destinations[target];
}
inline std::string depthLabel(int group, int target, bool slice) {
    using D = skan::Destination;
    const auto dest = static_cast<D>(target);
    const char* name = targetName(target, slice);
    switch (dest) {
        case D::PosRandom: name = "Pos Rnd"; break;
        case D::SizeRandom: name = "Size Rnd"; break;
        case D::PitchRandom: name = "Rnd Pit"; break;
        case D::Spread: name = "Spread"; break;
        case D::Resonance: name = "Res"; break;
        default: break;
    }
    // Unplaced parameters don't inherit a section prefix in CE's picker.
    const bool hidden = slice && (dest == D::Texture || (dest >= D::PosRandom && dest <= D::Scan));
    constexpr const char* marks[] = {"~1", "~2", "^1", "^2"};
    constexpr const char* sources[] = {"Lfo 1", "Lfo 2", "Env 1", "Env 2"};
    return fmt::format("{}{}{} < {}", marks[group], hidden ? " " : "", name, sources[group]);
}

inline bool connected(const Patch& patch, int id) {
    const float v = patch.getParamValue(id).value_or(0);
    return skan::IsFinite(v) && v != 0;
}
// Check base values, not a moving macro or a zero crossing in an LFO.
inline bool full(const Patch& patch, int group, int exclude) {
    int used = 0;
    for (int slot = 0; slot < 2; ++slot) {
        const int id = oldId(group,slot);
        if (id + 1 != exclude && binding(patch,id) && connected(patch,id+1)) ++used;
    }
    for (int target = 1; target <= kTargets && used < 2; ++target) {
        const int id = directId(group,target);
        if (id != exclude && connected(patch,id)) ++used;
    }
    return used >= 2;
}

inline std::string depthText(const Patch& patch, int id, float v) {
    const int group = sourceGroup(id);
    const int target = id >= kDirect ? (id - kDirect) % kTargets + 1 : binding(patch, id - 1);
    if (v == 0) return full(patch,group,id) ? "Full" : "Off";
    const bool pitch = target == static_cast<int>(skan::Destination::Pitch);
    const float halfStep = pitch ? .05f / skan::kModPitchSemitones : .005f;
    if (v > -halfStep && v < halfStep)
        return pitch ? (v < 0 ? "-<0.1 st" : "+<0.1 st") : (v < 0 ? "-<1 %" : "+<1 %");
    return formatDepth(v, pitch);
}

// Resolve the two DSP sends on parameter changes only. Never allocate or
// inspect host parameters in the sample loop. Preserve A/B summation order.
struct DirectRouting {
    skan::Routing legacy;
    float extra[4][kTargets]{};
    bool assigned[4][kTargets]{};
    bool owner = false;
    enum class Correction { Idle, Writing, Delivered };
    Correction correction = Correction::Idle;

    void apply(skan::Engine& engine, Patch* patch, int id, float value) {
        if (id == kSavedSleep) {
            if (owner && patch) mirrorSleep(*patch, value);
            return;
        }
        const bool direct = id >= kDirect;
        const int group = sourceGroup(id);
        const bool depth = direct || id % 2 == 1;
        if (!skan::IsFinite(value)) {
            constexpr int amp = oldId(2, 0);
            value = id == amp ? kAmp : id == amp + 1 ? 1 : 0;
        }

        if (owner && patch && depth && corrected(*patch, group, id, value)) return;
        if (direct) {
            const int index = (id-kDirect)%kTargets;
            extra[group][index] = skan::Clamp(value,-1,1);
            assigned[group][index] = patch ? connected(*patch,id) : value != 0;
        } else {
            auto& route = legacy.sends[group][((id-kLfo)%kStride-4)/2];
            if (depth) route.depth = skan::Clamp(value,-1,1);
            else route.destination = static_cast<skan::Destination>(toIndex(value,kTargets));
        }
        resolve(engine.router.routing, patch, group);
    }

  private:
    // CE exposes its injected sleep switch only on the 3x3 Voice page.
    static void mirrorSleep(Patch& patch, float value) {
        const auto host = patch.getParamValue(kCount);
        const float sleep = value == 0 ? 0.f : 1.f;
        if (host && *host != sleep)
            patch.setParamValue(kCount, sleep, Patch::ParamChangeSource::kPatchAssign);
    }

    // The host normally calls back synchronously with a new per-voice
    // value (including macros). Never overwrite that with the stale edit.
    bool corrected(Patch& patch, int group, int id, float& value) {
        if (correction != Correction::Idle) {
            correction = Correction::Delivered;
            return false;
        }
        const float base = patch.getParamValue(id).value_or(0.f);
        if (!skan::IsFinite(base) || base == 0) return false;
        // An unbound A/B depth is not an edit to an active send.
        if (id < kDirect && !binding(patch, id - 1)) return false;
        // Snap only wheel roundoff, not valid sub-percent pitch settings.
        const bool residue = base > -1e-6f && base < 1e-6f;
        if (!residue && !full(patch, group, id)) return false;
        correction = Correction::Writing;
        patch.setParamValue(id, 0.f, Patch::ParamChangeSource::kPatchAssign);
        const bool delivered = correction == Correction::Delivered;
        correction = Correction::Idle;
        value = 0;
        return delivered;
    }

    void resolve(skan::Routing& routing, const Patch* patch, int group) const {
        auto& out = routing.sends[group];
        int used = 0;
        // Base routes own their slots even if a macro temporarily silences
        // one. A macro on a zero-base depth can only use a remaining slot.
        for (bool base : {true,false}) {
            for (int slot = 0; used < 2 && slot < 2; ++slot) {
                const auto& send = legacy.sends[group][slot];
                if (send.destination != skan::Destination::Off && (base || send.depth != 0) &&
                    (!patch || connected(*patch,oldId(group,slot)+1)) == base)
                    out[used++] = send;
            }
            for (int t = 1; used < 2 && t <= kTargets; ++t) {
                const float amount = extra[group][t-1];
                if ((base || amount != 0) && assigned[group][t-1] == base)
                    out[used++] = {static_cast<skan::Destination>(t),amount};
            }
        }
        while (used < 2) out[used++] = {};
    }
};
