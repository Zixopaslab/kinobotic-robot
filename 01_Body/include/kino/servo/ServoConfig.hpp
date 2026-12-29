#pragma once

#include <cstdint>
#include <string>

namespace kino::servo {

struct ServoConfig {
    std::string jointName;
    std::string model;
    std::uint8_t channel;
    std::uint16_t minimumPulseMicroseconds;
    std::uint16_t neutralPulseMicroseconds;
    std::uint16_t maximumPulseMicroseconds;
    bool reversed;
};

}  // namespace kino::servo
