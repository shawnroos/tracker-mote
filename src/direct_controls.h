// Inside routed. Preserve the saved A/B depths as the actual knobs on their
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
inline int depthId(const Patch& patch, int group, int target) {
    for (int slot = 0; slot < 2; ++slot) {
        const int id = oldId(group,slot);
        if (binding(patch,id) == target) return id + 1;
    }
    return directId(group,target);
}
inline std::string depthLabel(int group, int target, bool slice) {
    const char* name = destinations[target];
    if (slice) {
        if (target == 1) name = "Slice";
        if (target == 2) name = "Gate";
        if (target == 5) name = "Repeat";
    }
    return fmt::format("{} {} > {}", group < 2 ? "LFO" : "Env", group % 2 + 1, name);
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
    const bool direct = id >= kDirect;
    const int group = direct ? (id-kDirect)/kTargets : (id-kLfo)/kStride;
    const int target = direct ? (id-kDirect)%kTargets+1 : binding(patch,id-1);
    if (v == 0) return full(patch,group,id) ? "Full" : "Off";
    return formatDepth(v, target == static_cast<int>(skan::Destination::Pitch));
}

// Resolve the two DSP sends on parameter changes only. Never allocate or
// inspect host parameters in the sample loop. Preserve A/B summation order.
struct DirectRouting {
    skan::Routing legacy;
    float extra[4][kTargets]{};
    bool assigned[4][kTargets]{};
    bool owner = false;
    bool correcting = false;
    bool notified = false;

    void apply(skan::Engine& engine, Patch* patch, int id, float value) {
        if (id == kSavedSleep) {
            // CE adds sleep at kCount to the 3x3 Voice subsection, not the
            // Tracker grid. Keep the saved policy for free-running presets.
            if (owner && patch) {
                auto host = patch->getParamValue(kCount);
                const float sleep = value == 0 ? 0.f : 1.f;
                if (host && *host != sleep)
                    patch->setParamValue(kCount, sleep, Patch::ParamChangeSource::kPatchAssign);
            }
            return;
        }
        const bool direct = id >= kDirect;
        const int group = direct ? (id-kDirect)/kTargets : (id-kLfo)/kStride;
        const bool depth = direct || id % 2 == 1;
        if (!skan::IsFinite(value)) value = id == 42 ? kAmp : id == 43 ? 1 : 0;

        // A wheel crossing zero can leave a float residue that reads as
        // 0% but still occupies a send. Snap the base, not a macro's output.
        // CE notifies all voices synchronously; keep the corrected notification
        // (including any macro contribution) instead of replaying the old one.
        if (correcting) notified = true;
        if (owner && patch && depth && !correcting) {
            const float base = patch->getParamValue(id).value_or(0.f);
            if (skan::IsFinite(base) && base != 0 &&
                ((base > -.005f && base < .005f) || full(*patch,group,id))) {
                correcting = true;
                notified = false;
                patch->setParamValue(id, 0.f, Patch::ParamChangeSource::kPatchAssign);
                correcting = false;
                if (notified) return;
                value = 0;
            }
        }
        if (direct) {
            const int index = (id-kDirect)%kTargets;
            extra[group][index] = skan::Clamp(value,-1,1);
            assigned[group][index] = patch ? connected(*patch,id) : value != 0;
        } else {
            auto& route = legacy.sends[group][((id-kLfo)%kStride-4)/2];
            if (depth) route.depth = skan::Clamp(value,-1,1);
            else route.destination = static_cast<skan::Destination>(toIndex(value,kTargets));
        }
        auto& out = engine.router.routing.sends[group];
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
