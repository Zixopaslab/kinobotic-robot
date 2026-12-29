#pragma once

#include <chrono>
#include <cstdint>

namespace kino::safety {

// Policy values are safety boundaries, not normal tuning knobs. Phase 0 keeps
// hardware output locked and accepts only bounded controller commands.
class SafetyPolicy final {
public:
    static SafetyPolicy phase0() {
        return SafetyPolicy(
            0,
            1,
            1450,
            1550,
            std::chrono::milliseconds(2000),
            false);
    }

    // This policy must only be selected after the operator explicitly requests
    // a hardware test. It is intentionally limited to the two measured MG995
    // head servos and their verified Phase 0 pulse envelope.
    static SafetyPolicy phase0HeadHardwareTest() {
        return SafetyPolicy(
            0,
            1,
            1450,
            1550,
            std::chrono::milliseconds(2000),
            true);
    }

    bool permitsChannel(std::uint8_t channel) const {
        return channel >= minimumChannel_ && channel <= maximumChannel_;
    }

    bool permitsPulse(std::uint16_t pulseMicroseconds) const {
        return pulseMicroseconds >= absoluteMinimumPulseMicroseconds_ &&
               pulseMicroseconds <= absoluteMaximumPulseMicroseconds_;
    }

    bool permitsDuration(std::chrono::milliseconds duration) const {
        return duration.count() >= 0 && duration <= maximumCommandDuration_;
    }

    bool hardwareOutputAllowed() const {
        return hardwareOutputAllowed_;
    }

    std::chrono::milliseconds maximumCommandDuration() const {
        return maximumCommandDuration_;
    }

private:
    SafetyPolicy(
        std::uint8_t minimumChannel,
        std::uint8_t maximumChannel,
        std::uint16_t absoluteMinimumPulseMicroseconds,
        std::uint16_t absoluteMaximumPulseMicroseconds,
        std::chrono::milliseconds maximumCommandDuration,
        bool hardwareOutputAllowed)
        : minimumChannel_(minimumChannel),
          maximumChannel_(maximumChannel),
          absoluteMinimumPulseMicroseconds_(absoluteMinimumPulseMicroseconds),
          absoluteMaximumPulseMicroseconds_(absoluteMaximumPulseMicroseconds),
          maximumCommandDuration_(maximumCommandDuration),
          hardwareOutputAllowed_(hardwareOutputAllowed) {}

    std::uint8_t minimumChannel_;
    std::uint8_t maximumChannel_;
    std::uint16_t absoluteMinimumPulseMicroseconds_;
    std::uint16_t absoluteMaximumPulseMicroseconds_;
    std::chrono::milliseconds maximumCommandDuration_;
    bool hardwareOutputAllowed_;
};

}  // namespace kino::safety
