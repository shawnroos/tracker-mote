#pragma once

#include "gesture.h"
#include "performance.h"
#include "transport.h"
#include "wear.h"

namespace cuts {

using skan::SampleView;

// The editor and the voice use the same source time, including Fine.
inline float markFrame(const SampleView& s, float coarse, float fineMs) {
    const float hz = rate * s.rate_ratio;
    const float last = std::max(0.f, float(s.frames - 1) - hz * .015f);
    return skan::Clamp(coarse * last + .001f * fineMs * hz, 0, last);
}

class Deck {
public:
    void set(int i, float v) { value.set(i, v); }
    bool active() const { return pending || transport.active() || tail.playing; }
    void release() { transport.release(); }
    void stop() {
        pending = tail.playing = false;
        transport.stop();
        lastL = lastR = 0;
        source = {};
    }
    void trigger(int note, float velocity) {
        pending = true;
        key = note;
        transport.trigger(velocity);
    }
    void render(const SampleView& sample, float tempo, float* l, float* r, int count) {
        const bool newStrike = pending && sample.valid();
        if (newStrike) begin(sample);
        if (!sample.valid() || !sample.SameSource(source) || sample.rate_ratio != source.rate_ratio) {
            stop();
        }
        if (!active()) {
            std::fill_n(l, count, 0.f);
            std::fill_n(r, count, 0.f);
            lastL = lastR = 0;
            return;
        }
        const float speed = audition ? 1.f : skan::FastPow2(value[Speed]);
        transport.block(tempo, speed, frames);
        const Wear targetWear = audition ? Wear{} : Wear{value[Vinyl], value[Needle], value[Preamp]};
        if (newStrike) wear = targetWear;
        const bool changing = wear.vinyl != targetWear.vinyl || wear.needle != targetWear.needle ||
                              wear.preamp != targetWear.preamp;
        const float warpDelta = (speed - warp) / count;
        for (int i = 0; i < count; ++i) {
            float left = 0, right = 0;
            bool blendJoin = false;
            if (changing) wear.approach(targetWear);
            if (tail.playing) {
                const float end = (sample.frames - tail.frame) / (32.f * sample.rate_ratio);
                const float amp = transport.level() * value[Volume] * std::min(tail.attack, end) * tail.speed;
                interpolate(sample, tail.frame, tail.fraction, amp, left, right);
                tail.advance(sample);
            } else if (transport.active()) {
                const auto& clock = transport.rateNow();
                const float t = transport.position();
                Move m = gesture.at(t, transport.inLoop(), value[Space]);
                warp += warpDelta;
                if (transport.shaped()) {
                    // For a marked stroke zero is inside the travel. Warp
                    // either side independently so the crossing cannot move.
                    m.position *= warp / (1 + (warp - 1) * skan::Abs(m.position));
                }
                const float distance = skan::Abs(m.position - previous);
                previous = m.position;
                // A stationary stylus is silent, not a held DC sample.
                float motion = std::min(1.f, 3 * distance * clock.frames);
                float target = m.open ? 1.f : 0.f;
                gate += skan::Clamp(target - gate, -clock.slew, clock.slew);
                float amp = transport.level() * value[Volume] * gate * motion;
                if (!transport.inLoop()) amp *= std::min(1.f, (1 - t) * clock.edge);
                const float offset = span * m.position;
                const float pos = localStart + (reverse ? endOffset - offset : offset);
                // A pull past the start of a trimmed WAV is silence, not a
                // frozen first sample. Never shift the mark to make room.
                if (!marked || (pos >= 0 && pos <= localEnd))
                    read(sample, pos, amp, left, right);
                blendJoin = transition(transport.advance(frames), sample, pos);
            }
            // Carry only the old output across a choke, never an old WAV pointer.
            if (choke > 0) {
                left += (oldL - left) * choke;
                right += (oldR - right) * choke;
                choke -= 1.f / 32;
            }
            l[i] = lastL = left;
            r[i] = lastR = right;
            // A straight stroke can be at full level when it meets a
            // stationary hand. Ease the join just like a new strike.
            if (blendJoin) blendFromLast();
        }
    }

private:
    // Only boundaries can latch new motion, resize the source window
    // or hand off to the forward reader. Return true for a moving splice.
    bool transition(Transport::Event event, const SampleView& s, float position) {
        switch (event) {
            case Transport::Event::None: return false;
            case Transport::Event::Enter:
            case Transport::Event::Loop: {
                const float oldStart = start, oldSpan = span;
                gesture.nextLoop(value);
                window(s);
                transport.retime(Timing::loop(value, scores[cut]), frames);
                return (event == Transport::Event::Enter && gesture.blendJoin()) ||
                       start != oldStart || span != oldSpan;
            }
            case Transport::Event::Resume: return gesture.blendJoin();
            case Transport::Event::Pass:
                if (audition) {
                    window(s);
                    transport.retime({}, frames);
                } else {
                    gesture.nextPass(value);
                }
                resetStroke();
                return false;
            case Transport::Event::End:
                if (playThrough) {
                    position = marked || exitMode == ExitMode::Drop ? start : position + origin;
                    if (exitMode == ExitMode::Transient) position = nextAttack(s, start, rate * s.rate_ratio);
                    tail.start(skan::Clamp(position, 0, float(s.frames - 1)), exitMode);
                    tail.frame = std::min(tail.frame, s.frames - 1);
                }
                return false;
        }
        return false;
    }
    void resetStroke() {
        gate = 0;
        // The first frame crosses the mark at speed. Don't suppress it
        // with the normal rest-at-the-turn amplitude envelope.
        previous = marked || audition ? -1.f : gesture.at(0, false, value[Space]).position;
    }
    void window(const SampleView& s) {
        const auto& score = scores[cut];
        const float hz = rate * s.rate_ratio;
        start = markFrame(s, value[Mark], marked || audition ? value[Fine] : 0);
        const float available = float(s.frames - 1) - start;
        if (audition) {
            span = std::min(available + 1, .20f * hz);
            endOffset = 0;
            frames = std::max(32.f, rate * (span / hz));
        } else if (cut == Play) {
            // Lower C# plays the file once. The upper version slips a short
            // section first, leaving a remainder for the release at 1x.
            const float length = (marked && reverse ? start : available) + 1;
            span = playThrough ? std::min(length, hz * travelSeconds(value[Travel])) : length;
            endOffset = marked ? 0 : span - 1;
            const float seconds = span / hz;
            frames = std::max(32.f, rate * seconds);
        } else {
            const float room = marked ? std::max(start, available) : available;
            span = std::min(room, hz * score.travel * skan::FastPow2(value[Travel]));
            endOffset = marked ? 0 : span;
            frames = rate * score.seconds;
        }
        // Keep interpolation local on long records: at 2^20 frames a
        // float absolute position already jumps by 1/8 frame. Start at
        // a whole 64K boundary before the full reach of the backward hand.
        const float earliest = marked ? std::max(0.f, start - span) : start;
        origin = std::min(uint32_t(earliest), s.frames - 1) & ~65535u;
        localStart = start - origin;
        localEnd = float(s.frames - 1 - origin);
    }
    void blendFromLast() {
        oldL = lastL;
        oldR = lastR;
        choke = (oldL != 0 || oldR != 0) ? 1.f : 0.f;
    }
    void begin(const SampleView& s) {
        pending = tail.playing = false;
        source = s;
        playThrough = key >= 84 && key < 84 + CutCount;
        audition = key == 59 && value.choice(Start);
        marked = value.choice(Start) && !audition;
        cut = audition ? Play : Cut((key + 12) % CutCount); // MIDI 60 starts the classic row
        gesture.begin(cut, marked, value);
        transport.begin(value, gesture.join(), audition);
        reverse = !audition && value.choice(Reverse);
        exitMode = ExitMode(value.choice(Exit));
        window(s);
        warp = skan::FastPow2(value[Speed]);
        blendFromLast();
        // Include the new attack on frame zero even when stealing a note.
        if (marked && choke > 0) choke -= 1.f / 32;
        resetStroke();
    }
    void read(const SampleView& s, float pos, float amp, float& left, float& right) {
        pos = skan::Clamp(pos, 0, localEnd);
        const uint32_t local = std::min(uint32_t(pos), s.frames - 1 - origin);
        interpolate(s, origin + local, pos - float(local), amp, left, right);
    }
    void interpolate(const SampleView& s, uint32_t a, float mix, float amp,
                     float& left, float& right) {
        uint32_t b = std::min(a + 1, s.frames - 1);
        if (wear.active()) return wear.read(s, a, b, mix, amp, left, right);
        auto channel = [&](unsigned ch) {
            float x = s.data[a * s.stride + ch];
            float y = s.data[b * s.stride + ch];
            return (x + (y - x) * mix) * (amp / 32768.f);
        };
        left = channel(0);
        right = s.stereo ? channel(1) : left;
    }
    Controls value;
    Transport transport;
    Gesture gesture;
    SampleView source{}; // identity only, all PCM reads use the current block's view
    Cut cut = Baby;
    Runout tail;
    Wear wear;
    ExitMode exitMode = ExitMode::Release;
    int key = 60;
    bool pending = false, reverse = false, playThrough = false;
    bool marked = false, audition = false;
    uint32_t origin = 0;
    float localStart = 0, localEnd = 0;
    float start = 0, span = 0, endOffset = 0, frames = 32;
    float gate = 0, previous = 0, warp = 1;
    float choke = 0, oldL = 0, oldR = 0, lastL = 0, lastR = 0;
};

} // namespace cuts
