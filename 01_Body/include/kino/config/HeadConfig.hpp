#pragma once

#include "kino/servo/ServoConfig.hpp"

namespace kino::config {

// Verified on the Raspberry Pi PCA9685 at address 0x40 and approximately 50 Hz.
// Positive normalized motion means forward for pitch and right for yaw.
inline servo::ServoConfig headPitchServoConfig() {
    return {"head_pitch", "MG995", 0, 1450, 1500, 1550, false};
}

inline servo::ServoConfig headYawServoConfig() {
    return {"head_yaw", "MG995", 1, 1450, 1500, 1550, false};
}

}  // namespace kino::config
