#pragma once

#include "kino/core/Logger.hpp"

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <string>

namespace kino::config {

// Knobs are values that may be tuned during normal development without
// weakening the safety guarantees in SafetyPolicy.
struct Knobs final {
    std::chrono::milliseconds startupMoveDuration{1000};
    std::string pca9685Device{"/dev/i2c-1"};
    std::uint8_t pca9685Address{0x40};
    double pca9685PwmFrequencyHertz{50.0};
    std::size_t circularScanSteps{48};
    std::chrono::milliseconds circularScanStepDuration{125};

    std::string cameraOutputDirectory{"/home/kino/Videos/Kino"};
    std::chrono::milliseconds cameraWarmupDuration{2000};
    std::chrono::milliseconds cameraRecordingDuration{10000};
    std::uint16_t cameraWidth{1280};
    std::uint16_t cameraHeight{720};
    std::uint16_t cameraFramesPerSecond{30};

    core::LogLevel bodyLogLevel{core::LogLevel::Info};
    core::LogLevel headLogLevel{core::LogLevel::Info};
    core::LogLevel servoLogLevel{core::LogLevel::Info};
    core::LogLevel servoBusLogLevel{core::LogLevel::Debug};
    core::LogLevel cameraLogLevel{core::LogLevel::Info};
    core::LogLevel voiceLogLevel{core::LogLevel::Info};
};

}  // namespace kino::config
