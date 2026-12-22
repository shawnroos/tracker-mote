#pragma once

#include <array>
#include <cstdint>

namespace strung {

// CE delivers a row's note-ons before rendering any of its voices. Hold
// only pitch and lane data until that first render. Group by host patch,
// never by plugin, and never keep pointers to other voices.
class ChordBatch {
    struct Group {
        void* patch = nullptr;
        std::array<int, 4> pitches{};
        unsigned members = 0, waiting = 0;
    };
    std::array<Group, 3> groups{}; // CE has three instrument slots
public:
    struct Order { int rank = 0, count = 1; };
    struct Ticket {
        Group* group = nullptr;
        unsigned lane = 0;

        void cancel() {
            if (!group) return;
            // Before the first render a cancelled note doesn't participate.
            if (group->members == group->waiting) group->members &= ~(1u << lane);
            group->waiting &= ~(1u << lane);
            group = nullptr;
        }

        Order take() {
            Order result;
            if (!group) return result;
            int pitch = group->pitches[lane];
            result.count = 0;
            for (unsigned i = 0; i < group->pitches.size(); ++i) {
                if (!(group->members & (1u << i))) continue;
                ++result.count;
                int other = group->pitches[i];
                if (other < pitch || (other == pitch && i < lane)) ++result.rank;
            }
            group->waiting &= ~(1u << lane);
            group = nullptr;
            return result;
        }
    };

    Ticket join(void* patch, unsigned lane, int pitch) {
        if (!patch || lane >= 4) return {};
        Group* free = nullptr;
        for (auto& group : groups) {
            if (!group.waiting) free = &group;
            else if (group.patch == patch && group.members == group.waiting) {
                if (group.members & (1u << lane)) return {};
                free = &group;
                break;
            }
        }
        if (!free) return {}; // ungrouped notes still play on time
        free->patch = patch;
        free->pitches[lane] = pitch;
        free->waiting |= 1u << lane;
        free->members = free->waiting;
        return {free, lane};
    }
};
} // namespace strung
