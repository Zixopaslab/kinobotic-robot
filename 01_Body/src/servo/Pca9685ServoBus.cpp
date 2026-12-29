#include "kino/servo/Pca9685ServoBus.hpp"

#include <algorithm>
#include <cmath>
#include <sstream>
#include <thread>
#include <utility>

#ifdef __linux__
#include <fcntl.h>
#include <linux/i2c-dev.h>
#include <sys/ioctl.h>
#include <unistd.h>
#endif

namespace kino::servo {
namespace {

constexpr std::uint8_t kLed0OnLow = 0x06;
constexpr std::uint8_t kFullOff = 0x10;
constexpr std::uint8_t kChannelCount = 16;

#ifdef __linux__
constexpr std::uint8_t kMode1 = 0x00;
constexpr std::uint8_t kMode2 = 0x01;
constexpr std::uint8_t kPrescale = 0xFE;
constexpr std::uint8_t kSleep = 0x10;
constexpr std::uint8_t kAllCall = 0x01;
constexpr std::uint8_t kOutDrv = 0x04;
constexpr double kOscillatorHertz = 25'000'000.0;
#endif

}  // namespace

Pca9685ServoBus::Pca9685ServoBus(Pca9685Config config, core::Logger& logger)
    : config_(std::move(config)), logger_(logger) {}

Pca9685ServoBus::~Pca9685ServoBus() {
    if (initialized_) {
        stopAll();
    }
    closeDevice();
}

bool Pca9685ServoBus::initialize() {
    if (initialized_) {
        return true;
    }

#ifndef __linux__
    logger_.error("servo_bus", "PCA9685 hardware access is supported only on Linux");
    return false;
#else
    if (config_.pwmFrequencyHertz < 24.0 || config_.pwmFrequencyHertz > 1526.0) {
        logger_.error("servo_bus", "PCA9685 frequency is outside the supported range");
        return false;
    }

    fileDescriptor_ = ::open(config_.device.c_str(), O_RDWR);
    if (fileDescriptor_ < 0) {
        logger_.error("servo_bus", "Could not open " + config_.device);
        return false;
    }

    if (::ioctl(fileDescriptor_, I2C_SLAVE, config_.address) < 0) {
        logger_.error("servo_bus", "Could not select PCA9685 I2C address");
        closeDevice();
        return false;
    }

    // This board did not retain ALL_LED_OFF during bench testing. Disable and
    // later verify every individual output instead.
    for (std::uint8_t channel = 0; channel < kChannelCount; ++channel) {
        if (!disableChannel(channel)) {
            logger_.error("servo_bus", "Failed to disable every PCA9685 channel");
            closeDevice();
            return false;
        }
    }

    std::uint8_t oldMode = 0;
    if (!readRegister(kMode1, oldMode)) {
        closeDevice();
        return false;
    }

    const auto prescale = static_cast<std::uint8_t>(std::clamp(
        std::lround(kOscillatorHertz / (4096.0 * config_.pwmFrequencyHertz) - 1.0),
        3L,
        255L));
    const std::uint8_t sleepMode = static_cast<std::uint8_t>((oldMode & 0x7F) | kSleep);
    if (!writeRegister(kMode1, sleepMode) || !writeRegister(kPrescale, prescale) ||
        !writeRegister(kMode2, kOutDrv) || !writeRegister(kMode1, kAllCall)) {
        closeDevice();
        return false;
    }

    std::this_thread::sleep_for(std::chrono::milliseconds(1));

    for (std::uint8_t channel = 0; channel < kChannelCount; ++channel) {
        if (!disableChannel(channel)) {
            logger_.error("servo_bus", "PCA9685 output-disable verification failed");
            closeDevice();
            return false;
        }
    }

    initialized_ = true;
    std::ostringstream message;
    message << "PCA9685 ready on " << config_.device << " at address 0x" << std::hex
            << static_cast<unsigned int>(config_.address) << std::dec << ", prescale="
            << static_cast<unsigned int>(prescale);
    logger_.info("servo_bus", message.str());
    return true;
#endif
}

bool Pca9685ServoBus::isInitialized() const {
    return initialized_;
}

bool Pca9685ServoBus::writePulse(
    std::uint8_t channel,
    std::uint16_t pulseMicroseconds,
    std::chrono::milliseconds duration) {
    if (!initialized_ || channel >= kChannelCount) {
        logger_.error("servo_bus", "Rejected PCA9685 write before initialization or to invalid channel");
        return false;
    }

    const std::uint16_t count = pulseToCount(pulseMicroseconds);
    const std::uint8_t base = static_cast<std::uint8_t>(kLed0OnLow + 4 * channel);
    if (!writeRegister(base, 0x00) || !writeRegister(base + 1, 0x00) ||
        !writeRegister(base + 2, static_cast<std::uint8_t>(count & 0xFF)) ||
        !writeRegister(base + 3, static_cast<std::uint8_t>((count >> 8) & 0x0F))) {
        return false;
    }

    std::ostringstream message;
    message << "channel=" << static_cast<unsigned int>(channel) << " pulse="
            << pulseMicroseconds << "us count=" << count << " requested_duration="
            << duration.count() << "ms";
    logger_.debug("servo_bus", message.str());
    return true;
}

bool Pca9685ServoBus::stopAll() {
    if (fileDescriptor_ < 0) {
        return true;
    }

    bool success = true;
    for (std::uint8_t channel = 0; channel < kChannelCount; ++channel) {
        success = disableChannel(channel) && success;
    }
    initialized_ = false;
    logger_.warning("servo_bus", success ? "All PCA9685 outputs disabled"
                                         : "One or more PCA9685 outputs failed to disable");
    return success;
}

bool Pca9685ServoBus::writeRegister(std::uint8_t reg, std::uint8_t value) {
#ifdef __linux__
    const std::uint8_t data[2]{reg, value};
    if (::write(fileDescriptor_, data, sizeof(data)) != static_cast<ssize_t>(sizeof(data))) {
        logger_.error("servo_bus", "PCA9685 register write failed");
        return false;
    }
    return true;
#else
    static_cast<void>(reg);
    static_cast<void>(value);
    return false;
#endif
}

bool Pca9685ServoBus::readRegister(std::uint8_t reg, std::uint8_t& value) {
#ifdef __linux__
    if (::write(fileDescriptor_, &reg, 1) != 1 || ::read(fileDescriptor_, &value, 1) != 1) {
        logger_.error("servo_bus", "PCA9685 register read failed");
        return false;
    }
    return true;
#else
    static_cast<void>(reg);
    static_cast<void>(value);
    return false;
#endif
}

bool Pca9685ServoBus::disableChannel(std::uint8_t channel) {
    if (channel >= kChannelCount) {
        return false;
    }

    const std::uint8_t offHigh = static_cast<std::uint8_t>(kLed0OnLow + 4 * channel + 3);
    std::uint8_t readBack = 0;
    return writeRegister(offHigh, kFullOff) && readRegister(offHigh, readBack) &&
           (readBack & kFullOff) != 0;
}

std::uint16_t Pca9685ServoBus::pulseToCount(std::uint16_t pulseMicroseconds) const {
    const double count = static_cast<double>(pulseMicroseconds) *
                         config_.pwmFrequencyHertz * 4096.0 / 1'000'000.0;
    return static_cast<std::uint16_t>(std::clamp(std::lround(count), 0L, 4095L));
}

void Pca9685ServoBus::closeDevice() {
#ifdef __linux__
    if (fileDescriptor_ >= 0) {
        ::close(fileDescriptor_);
    }
#endif
    fileDescriptor_ = -1;
    initialized_ = false;
}

}  // namespace kino::servo
