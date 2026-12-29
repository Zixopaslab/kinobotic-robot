#include "kino/body/HeadController.hpp"
#include "kino/core/Logger.hpp"
#include "kino/safety/SafetyPolicy.hpp"
#include "kino/servo/DryRunServoBus.hpp"
#include "kino/servo/Servo.hpp"

#include <chrono>
#include <cstdlib>
#include <iostream>

namespace {

void require(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "Test failed: " << message << '\n';
        std::exit(1);
    }
}

}  // namespace

int main() {
    using namespace std::chrono_literals;

    kino::core::Logger logger(kino::core::LogLevel::Off);
    const auto safetyPolicy = kino::safety::SafetyPolicy::phase0();
    kino::servo::DryRunServoBus bus(logger);
    kino::servo::Servo servo(
        {"test_joint", "test_model", 0, 1450, 1500, 1550, false},
        bus,
        logger,
        safetyPolicy);

    require(servo.isConfigurationValid(), "valid configuration was rejected");
    require(servo.moveToNeutral(500ms), "neutral command failed");
    require(servo.lastCommandedPulseMicroseconds() == 1500, "neutral pulse is incorrect");
    require(servo.moveToPosition(-1.0, 500ms), "minimum position command failed");
    require(servo.lastCommandedPulseMicroseconds() == 1450, "minimum pulse is incorrect");
    require(servo.moveToPosition(1.0, 500ms), "maximum position command failed");
    require(servo.lastCommandedPulseMicroseconds() == 1550, "maximum pulse is incorrect");
    require(!servo.moveToPulse(1449, 500ms), "out-of-range pulse was accepted");
    require(!servo.moveToPosition(1.1, 500ms), "out-of-range position was accepted");
    require(!servo.moveToNeutral(10001ms), "duration beyond policy was accepted");

    kino::servo::Servo reversedServo(
        {"reversed_joint", "test_model", 1, 1450, 1500, 1550, true},
        bus,
        logger,
        safetyPolicy);
    require(reversedServo.moveToPosition(1.0, 500ms), "reversed command failed");
    require(
        reversedServo.lastCommandedPulseMicroseconds() == 1450,
        "reversed position did not map to the opposite endpoint");

    require(bus.commands().size() == 4, "unexpected number of accepted bus commands");

    kino::servo::Servo unsafeServo(
        {"unsafe_joint", "test_model", 2, 1450, 1500, 1550, false},
        bus,
        logger,
        safetyPolicy);
    require(!unsafeServo.isConfigurationValid(), "channel outside policy was accepted");

    kino::servo::DryRunServoBus headBus(logger);
    kino::body::HeadController head(headBus, logger, safetyPolicy);
    require(head.runPhase0CircularScan(8, 0ms), "circular head scan failed");
    require(headBus.commands().size() == 20, "circular scan command count is incorrect");

    std::cout << "All Kino Body servo tests passed\n";
    return 0;
}
