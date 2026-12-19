// Tracker flat layout only. The reference layout and 3x3 pages stay unchanged.
namespace direct {
inline void buildEditor(const Patch& patch, Patch::Metadata& metadata,
                        const std::vector<sdk::EditorElement>& effects) {
    using Element = sdk::EditorElement;
    const auto param = [](SkanParamId id) {
        return Element{.type = Element::Type::kParam, .id = *id};
    };
    // The selected tile is cached until the player changes tiles.
    // Keep Mode and Load WAV at fixed indices. Re-enter Engine after
    // changing Mode to refresh the grain-only rows below them.
    const bool slicing = isSlice(patch);
    auto& params = metadata.params;
    const auto byMode = [&](SkanParamId id, const char* label, auto format) {
        auto& p = params[*id];
        if (slicing) p.displayName = label;
        // Bridge formatters are shared. Select on the actual patch, never
        // on whichever part most recently rebuilt its metadata.
        auto grain = p.valueFormatter;
        p.valueFormatter = [grain, format](const Patch& part, float v) -> std::string {
            return isSlice(part) ? format(v) : grain(part, v);
        };
    };
    byMode(SkanParamId::kPosition, "Slice", [](float v) {
        return fmt::format("{} / 16", skan::BeatSlice::Index(v) + 1);
    });
    byMode(SkanParamId::kDensity, "Repeat", [](float v) {
        return fmt::format("1/{}", skan::BeatSlice::Division(v));
    });
    byMode(SkanParamId::kSize, "Gate", [](float v) {
        return fmt::format("{:.0f} %", skan::BeatSlice::Gate(v) * 100);
    });
    using Id = SkanParamId;
    using Rows = std::vector<Element>;
    auto append = [&](Rows& rows, Id id, skan::Destination dest) {
        rows.push_back(param(id));
        // Env 1/2 then LFO 1/2, including on the Amp row after Volume.
        for (int group : {2, 3, 0, 1}) {
            const int target = static_cast<int>(dest);
            // 0.3 permits A and B to target the same destination. Keep both
            // editable without merging depths or changing macro IDs.
            const int extra = directId(group, target);
            const auto label = depthLabel(group, target, slicing);
            bool bound = false;
            for (int slot = 0; slot < 2; ++slot) {
                const int destId = oldId(group, slot);
                if (binding(patch, destId) != target) continue;
                params[destId + 1].displayName = bound ? label + " B" : label;
                rows.push_back({.type = Element::Type::kParam, .id = destId + 1});
                bound = true;
            }
            params[extra].displayName = bound ? "Reserved" : label;
            if (!bound) rows.push_back({.type = Element::Type::kParam, .id = extra});
        }
    };
    using D = skan::Destination;
    Rows engineTile{param(Id::kTrigger), {.type = Element::Type::kSampleSlot, .id = 0}};
    Rows play, tuning, filter, mixer;
    if (!slicing) {
        append(engineTile, Id::kPositionRandom, D::PosRandom);
        append(engineTile, Id::kSizeRandom, D::SizeRandom);
        append(engineTile, Id::kJitter, D::Jitter);
    }
    append(play, Id::kPosition, D::Position);
    if (slicing) {
        append(play, Id::kDensity, D::Density);
        append(play, Id::kSize, D::Size);
        play.push_back(param(Id::kDirection));
    } else {
        append(play, Id::kScan, D::Scan);
        play.push_back(param(Id::kDirection));
        append(play, Id::kSize, D::Size);
        append(play, Id::kDensity, D::Density);
        append(play, Id::kTexture, D::Texture);
    }
    append(tuning, Id::kPitch, D::Pitch);
    append(tuning, Id::kFine, D::Fine);
    if (!slicing) append(tuning, Id::kPitchRandom, D::PitchRandom);
    append(filter, Id::kCutoff, D::Cutoff);
    append(filter, Id::kResonance, D::Resonance);
    filter.push_back(param(Id::kKeyTrack));
    append(mixer, Id::kVolume, D::Amp);
    if (!slicing) append(mixer, Id::kSpread, D::Spread);
    auto shapes = [&](int start) {
        Rows pair;
        for (int first : {start, start + kStride})
            for (int id = first; id < first + 4; ++id)
                pair.push_back({.type = Element::Type::kParam, .id = id});
        return pair;
    };
    metadata.layoutFlat = Patch::Metadata::EditorLayout{
        .sections = {
          { .name = "Engine", .shortName = "Engine", .elements = engineTile },
          { .name = "Play Shaper", .shortName = "Play", .elements = play },
          { .name = "Oscillator", .shortName = "Pitch", .elements = tuning },
          { .name = "Filter", .shortName = "Filter", .elements = filter },
          { .name = "Reverb FX", .shortName = "Reverb", .elements = effects },
          { .name = "Amp Mixer", .shortName = "Amp", .elements = mixer },
          { .name = "Envelopes", .shortName = "ENVs", .elements = shapes(kEnv) },
          { .name = "LFOs", .shortName = "LFOs", .elements = shapes(kLfo) },
        },
    };
}
} // namespace direct
