#pragma once

#include "kino/core/Logger.hpp"
#include "kino/safety/SafetyPolicy.hpp"
#include "kino/servo/IServoBus.hpp"
#include "kino/servo/Servo.hpp"

#include <chrono>
#include <cstddef>

namespace kino::body {

class HeadController final {
public:
    HeadController(
        servo::IServoBus& servoBus,
        core::Logger& logger,
        const safety::SafetyPolicy& safetyPolicy);

    bool moveToNeutral(std::chrono::milliseconds movementDuration);
    bool runPhase0MotionTest(std::chrono::milliseconds stepDuration);
    bool runPhase0CircularScan(
        std::size_t stepCount,
        std::chrono::milliseconds stepDuration);

private:
    bool moveAndHold(
        servo::Servo& joint,
        double normalizedPosition,
        const char* movementName,
        std::chrono::milliseconds duration);
    bool moveToPoseAndHold(
        double pitchPosition,
        double yawPosition,
        std::chrono::milliseconds duration);

    core::Logger& logger_;
    servo::Servo pitch_;
    servo::Servo yaw_;
};

}  // namespace kino::body
