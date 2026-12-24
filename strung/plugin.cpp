// Keep the SDK math used by the published patches. Use the C ABI for
// selection and playing: no proxy, heap-built Patch or legato note stack.
#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"
#define STRUNG_CE
#include "engine.h"
#include "editor.h"

namespace {
using namespace strung;
static_assert(polysynth::kAudioBufferSize == block && polysynth::sdk::kSampleRate == rate);
const PsynHostApi* host;
ChordBatch chords;

// One pluck per lane. A stolen key is gone, not a candidate for a new
// attack on note-off. The last pitch remains available for CE's allocator.
struct Lane {
    explicit Lane(int index) : engine(index), index(index) {}
    ~Lane() { pending.cancel(); }

    Voice engine;
    const int index;
    void* patch = nullptr;
    ChordBatch::Ticket pending;
    int last = -1;
    float velocity = 0, bend = 0;
    std::array<float, block> trace{};

    bool held() const { return pending.group || engine.gated(); }
    void reset() {
        pending.cancel();
        engine.reset();
        trace.fill(0);
        last = -1;
        bend = 0;
    }
    void midi(const PsynMidiEvent& event) {
        switch (event.type) {
        case PSYN_MIDI_NOTE_ON:
            if (event.data2) {
                pending.cancel();
                last = event.data1;
                velocity = std::min(1.f, event.data2 / 127.f);
                if (engine.humanized()) pending = chords.join(patch, index, last);
                if (!pending.group) engine.pluck(last, velocity);
                break;
            }
            [[fallthrough]];
        case PSYN_MIDI_NOTE_OFF:
            if (event.data1 == last) {
                pending.cancel();
                engine.release();
            }
            break;
        case PSYN_MIDI_PITCH_BEND:
            bend = event.pitch_bend * 2.f / 8191.f;
            break;
        }
    }
    void render(float* direct, float* force, float tempo) {
        if (pending.group) engine.pluck(last, velocity, pending.take());
        engine.render(direct, force, bend, tempo);
        // CE reuses its output buffers. Keep a private snapshot for the graph.
        // Small fixed copies inline on ARM instead of calling nano's byte loop.
        constexpr int chunk = 8;
        static_assert(block % chunk == 0);
        for (int i = 0; i < block; i += chunk)
            __builtin_memcpy(trace.data() + i, direct + i, chunk * sizeof(float));
    }
};

// CE calls post-process only on lane zero. Allocate its bed together
// with that lane so partial creation cannot leave a dangling shared bus.
struct Lead final : Lane {
    Lead() : Lane(0) {}
    StringBed bed;
};

Lane& lane(void* v) { return *static_cast<Lane*>(v); }
Lead& lead(void* v) { return static_cast<Lead&>(lane(v)); }

const PsynPluginApi api = {
    .create_metadata = [](const void*, void* builder) { describe(*host, builder); },
    .format_param = [](const void* patch, int id, float value, char* out, int capacity) {
        return format(*host, patch, id, value, out, capacity);
    },
    .create_voice = [](int index) -> void* {
        if (index < 0 || index >= 4) return nullptr;
        void* slot = host->slot_alloc(index ? sizeof(Lane) : sizeof(Lead), alignof(Lead));
        if (!slot) return nullptr;
        return index ? new (slot) Lane(index) : static_cast<Lane*>(new (slot) Lead);
    },
    .destroy_voice = [](void* v) {
        if (!v) return;
        if (lane(v).index == 0) lead(v).~Lead();
        else lane(v).~Lane();
        host->slot_free(v);
    },
    .voice_set_patch = [](void* v, void* patch) {
        auto& l = lane(v);
        if (patch != l.patch) l.pending.cancel();
        l.patch = patch;
    },
    .voice_on_midi_event = [](void* v, const PsynVoiceContext*, const PsynMidiEvent* e) {
        lane(v).midi(*e);
    },
    .voice_on_param_change = [](void* v, int i, bool present, float value) {
        if (present && i >= 0 && i < count) lane(v).engine.set(i, value);
    },
    .voice_render_audio = [](void* v, const PsynVoiceContext* ctx, float* l, float* r, float* const*, int) {
        lane(v).render(l, r, ctx->tempo);
    },
    .voice_render_post_process = [](void* v, const PsynVoiceContext*, float* l, float* r) {
        if (!lane(v).index) lane(v).engine.resonate(lead(v).bed, l, r);
    },
    .voice_render_graph = [](void* v, float* out, int n) {
        for (int i = 0; i < n; ++i) out[i] = lane(v).trace[i * block / n];
    },
    .voice_is_active = [](void* v) { return lane(v).pending.group || lane(v).engine.active(); },
    .voice_handles_note = [](void* v, uint8_t note) { return lane(v).held() && lane(v).last == note; },
    .voice_handles_any_note = [](void* v) { return lane(v).held(); },
    .voice_get_last_note = [](void* v) { return lane(v).last; },
    .voice_get_current_velocity = [](void* v, float* value) {
        if (!lane(v).held() || !value) return false;
        *value = lane(v).velocity;
        return true;
    },
    .voice_clear_previous_notes = [](void*) {}, // No previous keys to restore.
    .voice_reset = [](void* v) {
        lane(v).reset();
        if (!lane(v).index) lead(v).bed.reset();
    },
    .voice_tick_idle = nullptr,
    .randomize_patch = nullptr,
};
} // namespace

extern "C" const PsynPluginApi* psyn_plugin_entry(const PsynHostApi* services) {
    if (!services || services->api_version != PSYN_API_VERSION ||
        services->block_size != block || services->sample_rate != rate) return nullptr;
    host = services;
    return &api;
}
