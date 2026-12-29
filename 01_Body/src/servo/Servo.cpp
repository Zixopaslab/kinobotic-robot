#include "kino/servo/Servo.hpp"

#include <algorithm>
#include <cmath>
#include <sstream>
#include <utility>

namespace kino::servo {

Servo::Servo(
    ServoConfig config,
    IServoBus& bus,
    core::Logger& logger,
    const safety::SafetyPolicy& safetyPolicy)
    : config_(std::move(config)),
      bus_(bus),
      logger_(logger),
      safetyPolicy_(safetyPolicy) {
    if (!isConfigurationValid()) {
        logger_.error("servo", "Invalid configuration for joint: " + config_.jointName);
    }
}

const ServoConfig& Servo::config() const {
    return config_;
}

bool Servo::isConfigurationValid() const {
    return !config_.jointName.empty() && safetyPolicy_.permitsChannel(config_.channel) &&
           safetyPolicy_.permitsPulse(config_.minimumPulseMicroseconds) &&
           safetyPolicy_.permitsPulse(config_.neutralPulseMicroseconds) &&
           safetyPolicy_.permitsPulse(config_.maximumPulseMicroseconds) &&
           config_.minimumPulseMicroseconds <= config_.neutralPulseMicroseconds &&
           config_.neutralPulseMicroseconds <= config_.maximumPulseMicroseconds;
}

bool Servo::moveToPulse(
    std::uint16_t pulseMicroseconds,
    std::chrono::milliseconds duration) {
    if (!isConfigurationValid()) {
        logger_.error("servo", "Rejected command for an invalid servo configuration");
        return false;
    }

    if (!safetyPolicy_.permitsDuration(duration)) {
        std::ostringstream message;
        message << "Rejected unsafe duration " << duration.count() << " ms for "
                << config_.jointName << "; policy maximum is "
                << safetyPolicy_.maximumCommandDuration().count() << " ms";
        logger_.error("servo", message.str());
        return false;
    }

    if (pulseMicroseconds < config_.minimumPulseMicroseconds ||
        pulseMicroseconds > config_.maximumPulseMicroseconds) {
        std::ostringstream message;
        message << "Rejected out-of-range pulse " << pulseMicroseconds << " us for "
                << config_.jointName;
        logger_.error("servo", message.str());
        return false;
    }

    if (!bus_.writePulse(config_.channel, pulseMicroseconds, duration)) {
        logger_.error("servo", "Controller rejected command for " + config_.jointName);
        return false;
    }

    lastCommandedPulseMicroseconds_ = pulseMicroseconds;
    return true;
}

bool Servo::moveToPosition(
    double normalizedPosition,
    std::chrono::milliseconds duration) {
    if (!std::isfinite(normalizedPosition) || normalizedPosition < -1.0 ||
        normalizedPosition > 1.0) {
        logger_.error("servo", "Normalized position must be between -1.0 and 1.0");
        return false;
    }

    if (config_.reversed) {
        normalizedPosition = -normalizedPosition;
    }

    return moveToPulse(positionToPulse(normalizedPosition), duration);
}

bool Servo::moveToNeutral(std::chrono::milliseconds duration) {
    return moveToPulse(config_.neutralPulseMicroseconds, duration);
}

std::optional<std::uint16_t> Servo::lastCommandedPulseMicroseconds() const {
    return lastCommandedPulseMicroseconds_;
}

std::uint16_t Servo::positionToPulse(double normalizedPosition) const {
    const double endpoint = normalizedPosition < 0.0
                                ? static_cast<double>(config_.minimumPulseMicroseconds)
                                : static_cast<double>(config_.maximumPulseMicroseconds);
    const double neutral = static_cast<double>(config_.neutralPulseMicroseconds);
    const double pulse = neutral + std::abs(normalizedPosition) * (endpoint - neutral);
    return static_cast<std::uint16_t>(std::lround(pulse));
}

}  // namespace kino::servo
