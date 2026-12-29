#pragma once

#include "kino/core/Logger.hpp"
#include "kino/servo/IServoBus.hpp"

#include <chrono>
#include <cstdint>
#include <mutex>
#include <vector>

namespace kino::servo {

struct DryRunCommand {
    std::uint8_t channel;
    std::uint16_t pulseMicroseconds;
    std::chrono::milliseconds duration;
};

class DryRunServoBus final : public IServoBus {
public:
    explicit DryRunServoBus(core::Logger& logger);

    bool writePulse(
        std::uint8_t channel,
        std::uint16_t pulseMicroseconds,
        std::chrono::milliseconds duration) override;

    bool stopAll() override;
    std::vector<DryRunCommand> commands() const;

private:
    core::Logger& logger_;
    mutable std::mutex mutex_;
    std::vector<DryRunCommand> commands_;
};

}  // namespace kino::servo
