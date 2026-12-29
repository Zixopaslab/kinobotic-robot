#pragma once

#include <chrono>
#include <cstdint>

namespace kino::servo {

class IServoBus {
public:
    virtual ~IServoBus() = default;

    virtual bool writePulse(
        std::uint8_t channel,
        std::uint16_t pulseMicroseconds,
        std::chrono::milliseconds duration) = 0;

    virtual bool stopAll() = 0;
};

}  // namespace kino::servo
