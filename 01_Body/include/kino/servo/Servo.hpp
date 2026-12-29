#pragma once

#include "kino/core/Logger.hpp"
#include "kino/safety/SafetyPolicy.hpp"
#include "kino/servo/IServoBus.hpp"
#include "kino/servo/ServoConfig.hpp"

#include <chrono>
#include <cstdint>
#include <optional>

namespace kino::servo {

class Servo {
public:
    Servo(
        ServoConfig config,
        IServoBus& bus,
        core::Logger& logger,
        const safety::SafetyPolicy& safetyPolicy);

    const ServoConfig& config() const;
    bool isConfigurationValid() const;

    bool moveToPulse(
        std::uint16_t pulseMicroseconds,
        std::chrono::milliseconds duration);

    bool moveToPosition(
        double normalizedPosition,
        std::chrono::milliseconds duration);

    bool moveToNeutral(std::chrono::milliseconds duration);
    std::optional<std::uint16_t> lastCommandedPulseMicroseconds() const;

private:
    std::uint16_t positionToPulse(double normalizedPosition) const;

    ServoConfig config_;
    IServoBus& bus_;
    core::Logger& logger_;
    const safety::SafetyPolicy& safetyPolicy_;
    std::optional<std::uint16_t> lastCommandedPulseMicroseconds_;
};

}  // namespace kino::servo
