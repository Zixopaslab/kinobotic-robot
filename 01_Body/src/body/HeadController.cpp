#include "kino/body/HeadController.hpp"

#include "kino/config/HeadConfig.hpp"

#include <cmath>
#include <thread>

namespace kino::body {

HeadController::HeadController(
    servo::IServoBus& servoBus,
    core::Logger& logger,
    const safety::SafetyPolicy& safetyPolicy)
    : logger_(logger),
      pitch_(config::headPitchServoConfig(), servoBus, logger, safetyPolicy),
      yaw_(config::headYawServoConfig(), servoBus, logger, safetyPolicy) {}

bool HeadController::moveToNeutral(std::chrono::milliseconds movementDuration) {
    logger_.info("head", "Moving pitch and yaw to measured neutral");
    return pitch_.moveToNeutral(movementDuration) &&
           yaw_.moveToNeutral(movementDuration);
}

bool HeadController::runPhase0MotionTest(std::chrono::milliseconds stepDuration) {
    if (!moveToNeutral(stepDuration)) {
        return false;
    }
    std::this_thread::sleep_for(stepDuration);

    return moveAndHold(pitch_, 1.0, "pitch forward", stepDuration) &&
           moveAndHold(pitch_, -1.0, "pitch backward", stepDuration) &&
           moveAndHold(pitch_, 0.0, "pitch center", stepDuration) &&
           moveAndHold(yaw_, 1.0, "yaw right", stepDuration) &&
           moveAndHold(yaw_, -1.0, "yaw left", stepDuration) &&
           moveAndHold(yaw_, 0.0, "yaw center", stepDuration);
}

bool HeadController::runPhase0CircularScan(
    std::size_t stepCount,
    std::chrono::milliseconds stepDuration) {
    if (stepCount < 8) {
        logger_.error("head", "Circular scan requires at least eight steps");
        return false;
    }
    if (!moveToNeutral(stepDuration)) {
        return false;
    }
    std::this_thread::sleep_for(stepDuration);

    logger_.info("head", "Starting circular scan inside measured Phase 0 limits");
    constexpr double pi = 3.14159265358979323846;
    for (std::size_t step = 0; step < stepCount; ++step) {
        const double angle = 2.0 * pi * static_cast<double>(step) /
                             static_cast<double>(stepCount);
        const double pitchPosition = std::sin(angle);
        const double yawPosition = std::cos(angle);
        if (!moveToPoseAndHold(pitchPosition, yawPosition, stepDuration)) {
            return false;
        }
    }

    logger_.info("head", "Circular scan complete; returning to center");
    return moveToPoseAndHold(0.0, 0.0, stepDuration);
}

bool HeadController::moveAndHold(
    servo::Servo& joint,
    double normalizedPosition,
    const char* movementName,
    std::chrono::milliseconds duration) {
    logger_.info("head", movementName);
    if (!joint.moveToPosition(normalizedPosition, duration)) {
        return false;
    }
    std::this_thread::sleep_for(duration);
    return true;
}

bool HeadController::moveToPoseAndHold(
    double pitchPosition,
    double yawPosition,
    std::chrono::milliseconds duration) {
    if (!pitch_.moveToPosition(pitchPosition, duration) ||
        !yaw_.moveToPosition(yawPosition, duration)) {
        return false;
    }
    std::this_thread::sleep_for(duration);
    return true;
}

}  // namespace kino::body
