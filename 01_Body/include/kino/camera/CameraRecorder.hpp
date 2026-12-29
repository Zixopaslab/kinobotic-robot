#pragma once

#include "kino/core/Logger.hpp"

#include <chrono>
#include <cstdint>
#include <string>

namespace kino::camera {

struct CameraRecordingConfig {
    std::string outputDirectory;
    std::chrono::milliseconds duration;
    std::uint16_t width;
    std::uint16_t height;
    std::uint16_t framesPerSecond;
};

class CameraRecorder final {
public:
    explicit CameraRecorder(core::Logger& logger);
    ~CameraRecorder();

    CameraRecorder(const CameraRecorder&) = delete;
    CameraRecorder& operator=(const CameraRecorder&) = delete;

    bool start(const CameraRecordingConfig& config);
    bool isRunning();
    bool wait();
    bool stop();

    const std::string& outputPath() const;

private:
    static std::string makeTimestampedOutputPath(const std::string& outputDirectory);
    bool finishProcess(bool requestStop);

    core::Logger& logger_;
    int childProcessId_{-1};
    std::string outputPath_;
};

}  // namespace kino::camera
