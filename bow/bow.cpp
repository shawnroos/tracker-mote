// BOW uses the CE C ABI directly: one checked slot per voice, no patch
// proxy. CE sends the final macro-adjusted values through on_param_change.
#include "engine.h"
#include "metadata.h"
#include <algorithm>
#include <new>

namespace {
constexpr int frames = 128;
const PsynHostApi* host;

struct Voice {
    explicit Voice(int index) : engine(index) {}

    bow::Engine engine;
    float graph[frames]{};
    float bend = 0;
    struct Key { uint8_t note; float velocity; };
    Key keys[8]; // Same last-note priority and capacity as CE CustomSynthVoice.
    int count = 0;
    int last = -1;

    int find(uint8_t note) const {
        for (int i = 0; i < count; ++i) if (keys[i].note == note) return i;
        return count;
    }
    void remove(int i) {
        for (++i; i < count; ++i) keys[i-1] = keys[i];
        --count;
    }
    void playTop(bool connected) {
        const Key key = keys[count-1];
        last = key.note;
        engine.start(key.note, key.velocity, connected);
    }
    void press(uint8_t note, uint8_t velocity) {
        // A pluck is a single strike, never a candidate for legato return.
        if (engine.plucked()) count = 0;
        const bool connected = count != 0;
        const int i = find(note);
        if (i < count) remove(i);
        if (count == 8) remove(0);
        keys[count++] = {note, velocity / 127.f};
        playTop(connected);
        if (engine.plucked()) clearPrevious();
    }
    void release(uint8_t note) {
        const int i = find(note);
        if (i == count) return;
        remove(i);
        if (!count) engine.stop();
        else if (i == count) playTop(true);
    }
    void clearPrevious() {
        if (count > 1) { keys[0] = keys[count-1]; count = 1; }
    }
    void midi(const PsynMidiEvent& event) {
        switch (event.type) {
        case PSYN_MIDI_NOTE_ON:
            if (event.data2) { press(event.data1, event.data2); break; }
            [[fallthrough]];
        case PSYN_MIDI_NOTE_OFF: release(event.data1); break;
        case PSYN_MIDI_PITCH_BEND: bend = event.pitch_bend * 2.f / 8191.f; break;
        }
    }
    void render(float* left, float* right, float tempo) {
        engine.render(left, right, frames, bend, tempo);
        if (!engine.gated()) count = 0; // Includes the pluck's automatic lift.
        for (int i = 0; i < frames; ++i) graph[i] = .5f * (left[i] + right[i]);
    }
    void reset() {
        engine.reset();
        count = 0;
        last = -1;
        bend = 0;
        std::fill_n(graph, frames, 0.f);
    }
};

Voice& voice(void* v) { return *static_cast<Voice*>(v); }

const PsynPluginApi api = {
    .create_metadata = [](const void*, void* builder) { bow::describe(*host, builder); },
    .format_param = bow::format,
    .create_voice = [](int index) -> void* {
        void* slot = host->slot_alloc(sizeof(Voice), alignof(Voice));
        return slot ? new (slot) Voice(index) : nullptr;
    },
    .destroy_voice = [](void* v) {
        if (!v) return;
        voice(v).~Voice();
        host->slot_free(v);
    },
    .voice_set_patch = [](void*, void*) {},
    .voice_on_midi_event = [](void* v, const PsynVoiceContext*, const PsynMidiEvent* event) {
        voice(v).midi(*event);
    },
    .voice_on_param_change = [](void* v, int id, bool present, float value) {
        if (present && id >= 0 && id < bow::Count) voice(v).engine.set(id, value);
    },
    .voice_render_audio = [](void* v, const PsynVoiceContext* ctx, float* l, float* r, float* const*, int) {
        voice(v).render(l, r, ctx->tempo);
    },
    .voice_render_post_process = nullptr,
    .voice_render_graph = [](void* v, float* out, int count) {
        for (int i = 0; i < count; ++i) out[i] = voice(v).graph[i * frames / count];
    },
    .voice_is_active = [](void* v) { return voice(v).engine.active(); },
    .voice_handles_note = [](void* v, uint8_t note) { return voice(v).find(note) < voice(v).count; },
    .voice_handles_any_note = [](void* v) { return voice(v).count != 0; },
    .voice_get_last_note = [](void* v) { return voice(v).last; },
    .voice_get_current_velocity = [](void* v, float* velocity) {
        const Voice& state = voice(v);
        if (!state.count || !velocity) return false;
        *velocity = state.keys[state.count-1].velocity;
        return true;
    },
    .voice_clear_previous_notes = [](void* v) { voice(v).clearPrevious(); },
    .voice_reset = [](void* v) { voice(v).reset(); },
    .voice_tick_idle = nullptr,
    .randomize_patch = nullptr,
};
} // namespace

extern "C" const PsynPluginApi* psyn_plugin_entry(const PsynHostApi* services) {
    if (!services || services->api_version != PSYN_API_VERSION || services->block_size != frames ||
        services->sample_rate != bow::rate) return nullptr;
    host = services;
    return &api;
}
