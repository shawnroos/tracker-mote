#pragma once
#include "manual.h"

namespace b3 {
// A key's index fixes its place in both float32 sums, independent of the
// CE slot receiving its MIDI. Strike order belongs to the keyboard too.
struct Finger {
    Key key;
    ModNote mod;
    float pressure = 0, nextPressure = 0;
    int pitch = -1;
    uint32_t strike = 0;
};

struct Keyboard {
    static constexpr int limit = 4;
    Finger keys[limit]{};
    uint32_t serial = 0;
    float basePressure = 0;

    int held(int pitch) const {
        for (int i = 0; i < limit; ++i)
            if (keys[i].key.down && keys[i].pitch == pitch) return i;
        return -1;
    }

    bool older(int a, int b) const {
        return serial - keys[a].strike > serial - keys[b].strike;
    }

    // Prefer a free key, then a matching tail, then the oldest released
    // key. Only steal a held key when every key is down.
    int select(int capacity, int pitch) const {
        int oldest = 0, tail = -1;
        for (int i = 0; i < capacity; ++i) {
            const auto& f = keys[i];
            if (!f.key.active()) return i;
            if (!f.key.down && f.pitch == pitch) tail = i;
            if (f.key.down != keys[oldest].key.down ? !f.key.down : older(i, oldest)) oldest = i;
        }
        return tail >= 0 ? tail : oldest;
    }

    void pressure(float base, float value, int slot, bool shared) {
        // A knob edit seeds future strikes. A live macro only follows the
        // keys sounding now. Neither changes a release tail in flight.
        if (base != basePressure) {
            basePressure = base;
            for (auto& f : keys) f.nextPressure = base;
        }
        for (int i = 0; i < limit; ++i) {
            auto& f = keys[i];
            if (shared ? f.key.down : i == slot) {
                f.nextPressure = value;
                if (f.key.down) f.pressure = value;
            }
        }
    }
};

// CE records a source on the slot receiving note-on. A note-off erases
// *all* registrations for that source on its receiving slot. Keep a route
// for each held key; a route is not an instruction to move its DSP state.
struct Routes {
    unsigned owner[Keyboard::limit]{};

    unsigned subscribers() const {
        return owner[0] | owner[1] | owner[2] | owner[3];
    }

    bool remapped() const {
        for (int i = 0; i < Keyboard::limit; ++i)
            if (owner[i] && owner[i] != (1u << i)) return true;
        return false;
    }

    int latest(const Keyboard& bank, unsigned slot) const {
        int last = -1;
        for (int i = 0; i < Keyboard::limit; ++i)
            if (owner[i] == slot && (last < 0 || bank.older(last, i))) last = i;
        return last;
    }

    void transfer(unsigned from, unsigned to) {
        for (auto& route : owner) if (route == from) route = to;
    }

    static unsigned first(unsigned mask) { return mask & -mask; }

    void vacate(unsigned slot) {
        unsigned peer = first(subscribers() & ~slot);
        if (peer) transfer(slot, peer);
    }

    unsigned releaseSlot(int key, unsigned members) const {
        unsigned slot = owner[key];
        if (subscribers() != slot) return slot;
        // Don't unsubscribe the last listener until its final key lifts.
        for (int i = 0; i < Keyboard::limit; ++i)
            if (i != key && owner[i]) return first(members & ~slot);
        return slot;
    }
};

struct Group {
    void* patch = nullptr;
    unsigned members = 0;
    Part part;
    Keyboard bank;
    Routes routes;
    float manual[block], percussion[block];
    unsigned replay = 0;

    // A new host slot doesn't acquire a MIDI source until its first strike.
    // Keep shared routing after growth until the inherited keys are released.
    bool paired() const { return members == 0b11; }
    bool shared() const { return paired() || routes.remapped(); }
    int capacity() const { return paired() ? 3 : __builtin_popcount(members); }
    bool extraActive() const { return paired() && bank.keys[2].key.active(); }

    int allocate(int slot, int pitch) {
        int key = slot;
        if (shared()) {
            routes.vacate(1u << slot);
            key = bank.held(pitch);
            if (key < 0) key = bank.select(capacity(), pitch);
        }
        routes.owner[key] = 1u << slot;
        auto& f = bank.keys[key];
        f.pitch = pitch;
        f.strike = ++bank.serial;
        f.pressure = f.nextPressure;
        return key;
    }

    int down(int slot, int pitch) const {
        if (shared()) return bank.held(pitch);
        const auto& f = bank.keys[slot];
        return f.key.down && f.pitch == pitch ? slot : -1;
    }

    // This chooses CE's recipient. A host that sends an off directly to
    // the attack slot must still release that pitch in the shared bank.
    bool handles(int slot, int pitch) const {
        int key = down(slot, pitch);
        return key >= 0 && routes.releaseSlot(key, members) == (1u << slot);
    }

    void lift(int key, float releaseMs) {
        routes.owner[key] = 0;
        part.lift(1u << key);
        bank.keys[key].key.lift(releaseMs);
    }

    void pressure(int slot, float base, float value) {
        // On growth CE replays global patch values to every slot. Don't
        // mistake that broadcast for live pressure returning to zero.
        unsigned bit = 1u << slot;
        bool replayed = replay & bit;
        replay &= ~bit;
        if (!replayed || value != base || base != bank.basePressure)
            bank.pressure(base, value, slot, shared());
    }

    void remove(unsigned bit) {
        int before = capacity();
        members &= ~bit;
        if (!members) {
            patch = nullptr;
            reset();
            return;
        }
        unsigned surviving = routes.subscribers() & members;
        routes.transfer(bit, Routes::first(surviving ? surviving : members));
        // Only a real loss of musical capacity evicts a key. A 3 -> 2
        // change leaves all three keys (including their tails) in place.
        int after = capacity();
        for (int i = before - 1; i >= after; --i) {
            int victim = bank.select(i + 1, -1);
            part.lift(1u << victim);
            if (victim != i) {
                bank.keys[victim] = bank.keys[i];
                routes.owner[victim] = routes.owner[i];
                part.wiring.lanes[victim] = part.wiring.lanes[i];
                if (bank.keys[i].key.down) part.held |= 1u << victim;
            }
            part.wiring.lanes[i] = {};
            part.held &= ~(1u << i);
            bank.keys[i] = {};
            bank.keys[i].nextPressure = bank.basePressure;
            routes.owner[i] = 0;
        }
    }

    void reset() {
        part = {};
        bank = {};
        routes = {};
        replay = 0;
    }
};

// Each sibling gets the same opaque host patch handle, not the address
// of its temporary SDK proxy. CE has at most eight voices across parts.
inline Group groups[8]{};

class Binding {
public:
    Group* group = nullptr;
    const int slot;
    const unsigned bit;
    explicit Binding(int index) : slot(index), bit(index >= 0 && index < Keyboard::limit ? 1u << index : 0) {}
    Binding(const Binding&) = delete;
    ~Binding() { if (group) group->remove(bit); }

    void bind(void* patch) {
        if (group) group->remove(bit);
        group = nullptr;
        if (!patch || !bit) return;
        Group* free = nullptr;
        for (auto& g : groups) {
            if (g.patch == patch) {
                if (g.members & bit) return;
                free = &g;
                break;
            }
            if (!g.patch) free = &g;
        }
        if (!free) return;
        group = free;
        group->patch = patch;
        group->members |= bit;
        if (group->part.held) group->replay = group->members;
    }
};
} // namespace b3
