#include "kino/servo/DryRunServoBus.hpp"

#include <sstream>

namespace kino::servo {

DryRunServoBus::DryRunServoBus(core::Logger& logger) : logger_(logger) {}

bool DryRunServoBus::writePulse(
    std::uint8_t channel,
    std::uint16_t pulseMicroseconds,
    std::chrono::milliseconds duration) {
    {
        std::lock_guard<std::mutex> lock(mutex_);
        commands_.push_back({channel, pulseMicroseconds, duration});
    }

    std::ostringstream message;
    message << "DRY RUN: channel=" << static_cast<unsigned int>(channel)
            << " pulse=" << pulseMicroseconds << "us duration=" << duration.count() << "ms";
    logger_.debug("servo_bus", message.str());
    return true;
}

bool DryRunServoBus::stopAll() {
    logger_.warning("servo_bus", "DRY RUN: stop-all requested");
    return true;
}

std::vector<DryRunCommand> DryRunServoBus::commands() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return commands_;
}

}  // namespace kino::servo
