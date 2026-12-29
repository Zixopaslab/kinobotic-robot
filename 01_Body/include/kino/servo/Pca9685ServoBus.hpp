#pragma once

#include "kino/core/Logger.hpp"
#include "kino/servo/IServoBus.hpp"

#include <chrono>
#include <cstdint>
#include <string>

namespace kino::servo {

struct Pca9685Config {
    std::string device{"/dev/i2c-1"};
    std::uint8_t address{0x40};
    double pwmFrequencyHertz{50.0};
};

class Pca9685ServoBus final : public IServoBus {
public:
    Pca9685ServoBus(Pca9685Config config, core::Logger& logger);
    ~Pca9685ServoBus() override;

    Pca9685ServoBus(const Pca9685ServoBus&) = delete;
    Pca9685ServoBus& operator=(const Pca9685ServoBus&) = delete;

    bool initialize();
    bool isInitialized() const;

    bool writePulse(
        std::uint8_t channel,
        std::uint16_t pulseMicroseconds,
        std::chrono::milliseconds duration) override;

    bool stopAll() override;

private:
    bool writeRegister(std::uint8_t reg, std::uint8_t value);
    bool readRegister(std::uint8_t reg, std::uint8_t& value);
    bool disableChannel(std::uint8_t channel);
    std::uint16_t pulseToCount(std::uint16_t pulseMicroseconds) const;
    void closeDevice();

    Pca9685Config config_;
    core::Logger& logger_;
    int fileDescriptor_{-1};
    bool initialized_{false};
};

}  // namespace kino::servo
