#include "kino/camera/CameraRecorder.hpp"

#include <chrono>
#include <ctime>
#include <filesystem>
#include <iomanip>
#include <sstream>
#include <system_error>

#ifdef __linux__
#include <cerrno>
#include <csignal>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

namespace kino::camera {

CameraRecorder::CameraRecorder(core::Logger& logger) : logger_(logger) {}

CameraRecorder::~CameraRecorder() {
    if (childProcessId_ > 0) {
        finishProcess(true);
    }
}

bool CameraRecorder::start(const CameraRecordingConfig& config) {
    if (childProcessId_ > 0) {
        logger_.error("camera", "A camera recording is already active");
        return false;
    }
    if (config.outputDirectory.empty() || config.duration.count() <= 0 ||
        config.width == 0 || config.height == 0 || config.framesPerSecond == 0) {
        logger_.error("camera", "Invalid camera recording configuration");
        return false;
    }

#ifndef __linux__
    static_cast<void>(config);
    logger_.error("camera", "Camera recording is supported only on Linux");
    return false;
#else
    std::error_code directoryError;
    std::filesystem::create_directories(config.outputDirectory, directoryError);
    if (directoryError) {
        logger_.error("camera", "Could not create video output directory");
        return false;
    }

    outputPath_ = makeTimestampedOutputPath(config.outputDirectory);
    const std::string duration = std::to_string(config.duration.count());
    const std::string width = std::to_string(config.width);
    const std::string height = std::to_string(config.height);
    const std::string frameRate = std::to_string(config.framesPerSecond);

    const pid_t child = ::fork();
    if (child < 0) {
        logger_.error("camera", "Could not start the camera process");
        return false;
    }

    if (child == 0) {
        ::execlp(
            "rpicam-vid",
            "rpicam-vid",
            "--nopreview",
            "--timeout",
            duration.c_str(),
            "--codec",
            "libav",
            "--libav-format",
            "mp4",
            "--width",
            width.c_str(),
            "--height",
            height.c_str(),
            "--framerate",
            frameRate.c_str(),
            "--output",
            outputPath_.c_str(),
            static_cast<char*>(nullptr));
        ::_exit(127);
    }

    childProcessId_ = static_cast<int>(child);
    logger_.info("camera", "Recording video to " + outputPath_);
    return true;
#endif
}

bool CameraRecorder::isRunning() {
#ifndef __linux__
    return false;
#else
    if (childProcessId_ <= 0) {
        return false;
    }

    int status = 0;
    pid_t result = -1;
    do {
        result = ::waitpid(static_cast<pid_t>(childProcessId_), &status, WNOHANG);
    } while (result < 0 && errno == EINTR);
    if (result == 0) {
        return true;
    }
    if (result == static_cast<pid_t>(childProcessId_)) {
        childProcessId_ = -1;
        logger_.error("camera", "Camera process exited before the head scan started");
    } else if (result < 0 && errno != EINTR) {
        childProcessId_ = -1;
        logger_.error("camera", "Could not query camera process status");
    }
    return false;
#endif
}

bool CameraRecorder::wait() {
    return finishProcess(false);
}

bool CameraRecorder::stop() {
    return finishProcess(true);
}

const std::string& CameraRecorder::outputPath() const {
    return outputPath_;
}

std::string CameraRecorder::makeTimestampedOutputPath(
    const std::string& outputDirectory) {
    const std::time_t now = std::time(nullptr);
    const std::tm* localTime = std::localtime(&now);

    std::ostringstream filename;
    filename << outputDirectory;
    if (!outputDirectory.empty() && outputDirectory.back() != '/') {
        filename << '/';
    }
    filename << "kino_head_scan_";
    if (localTime != nullptr) {
        filename << std::put_time(localTime, "%Y%m%d_%H%M%S");
    } else {
        filename << std::chrono::system_clock::now().time_since_epoch().count();
    }
    filename << ".mp4";
    return filename.str();
}

bool CameraRecorder::finishProcess(bool requestStop) {
#ifndef __linux__
    static_cast<void>(requestStop);
    return childProcessId_ <= 0;
#else
    if (childProcessId_ <= 0) {
        return true;
    }

    const pid_t child = static_cast<pid_t>(childProcessId_);
    if (requestStop && ::kill(child, SIGINT) < 0 && errno != ESRCH) {
        logger_.error("camera", "Could not request camera shutdown");
        return false;
    }

    int status = 0;
    pid_t result = -1;
    do {
        result = ::waitpid(child, &status, 0);
    } while (result < 0 && errno == EINTR);
    childProcessId_ = -1;

    if (result != child) {
        logger_.error("camera", "Could not wait for camera process");
        return false;
    }

    const bool success = WIFEXITED(status) && WEXITSTATUS(status) == 0;
    if (success) {
        logger_.info("camera", "Finished MP4 recording: " + outputPath_);
    } else {
        logger_.error("camera", "Camera process did not exit successfully");
    }
    return success;
#endif
}

}  // namespace kino::camera
