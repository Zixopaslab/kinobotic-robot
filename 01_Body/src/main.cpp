#include "kino/body/HeadController.hpp"
#include "kino/camera/CameraRecorder.hpp"
#include "kino/config/Knobs.hpp"
#include "kino/core/Logger.hpp"
#include "kino/safety/SafetyPolicy.hpp"
#include "kino/servo/DryRunServoBus.hpp"
#include "kino/servo/Pca9685ServoBus.hpp"

#include <chrono>
#include <iostream>
#include <memory>
#include <string>
#include <thread>

namespace {

enum class RunMode {
    DryRun,
    HardwareNeutralTest,
    HardwareMotionTest,
    HardwareCameraCircleTest,
};

}  // namespace

int main(int argc, char* argv[]) {
    RunMode runMode = RunMode::DryRun;
    if (argc == 2 && std::string(argv[1]) == "--hardware-neutral-test") {
        runMode = RunMode::HardwareNeutralTest;
    } else if (argc == 2 && std::string(argv[1]) == "--hardware-motion-test") {
        runMode = RunMode::HardwareMotionTest;
    } else if (
        argc == 2 && std::string(argv[1]) == "--hardware-camera-circle-test") {
        runMode = RunMode::HardwareCameraCircleTest;
    } else if (argc != 1) {
        std::cerr
            << "Usage: kino_body [--hardware-neutral-test|--hardware-motion-test|"
               "--hardware-camera-circle-test]\n";
        return 2;
    }

    const bool hardwareTest = runMode != RunMode::DryRun;
    const kino::config::Knobs knobs;
    const auto safetyPolicy = hardwareTest
                                  ? kino::safety::SafetyPolicy::phase0HeadHardwareTest()
                                  : kino::safety::SafetyPolicy::phase0();
    kino::core::Logger logger;
    logger.setLevel("body", knobs.bodyLogLevel);
    logger.setLevel("head", knobs.headLogLevel);
    logger.setLevel("servo", knobs.servoLogLevel);
    logger.setLevel("servo_bus", knobs.servoBusLogLevel);
    logger.setLevel("camera", knobs.cameraLogLevel);
    logger.setLevel("voice", knobs.voiceLogLevel);

    std::unique_ptr<kino::servo::IServoBus> servoBus;
    if (hardwareTest) {
        logger.warning(
            "body",
            "REAL HARDWARE TEST: keep the servo power switch within reach");
        auto hardwareBus = std::make_unique<kino::servo::Pca9685ServoBus>(
            kino::servo::Pca9685Config{
                knobs.pca9685Device,
                knobs.pca9685Address,
                knobs.pca9685PwmFrequencyHertz},
            logger);
        if (!hardwareBus->initialize()) {
            logger.error("body", "PCA9685 initialization failed; no motion requested");
            return 1;
        }
        servoBus = std::move(hardwareBus);
    } else {
        logger.info("body", "Kino Ver1 controller starting in safe dry-run mode");
        logger.info("body", "Phase 0 safety policy prohibits real hardware output");
        servoBus = std::make_unique<kino::servo::DryRunServoBus>(logger);
    }

    kino::body::HeadController head(*servoBus, logger, safetyPolicy);
    if (runMode == RunMode::HardwareCameraCircleTest) {
        const auto requiredRecordingDuration =
            knobs.cameraWarmupDuration +
            knobs.circularScanStepDuration *
                static_cast<std::chrono::milliseconds::rep>(
                    knobs.circularScanSteps + 2);
        if (knobs.cameraRecordingDuration <= requiredRecordingDuration) {
            logger.error("body", "Camera duration is too short for the configured scan");
            servoBus->stopAll();
            return 1;
        }

        kino::camera::CameraRecorder camera(logger);
        const kino::camera::CameraRecordingConfig cameraConfig{
            knobs.cameraOutputDirectory,
            knobs.cameraRecordingDuration,
            knobs.cameraWidth,
            knobs.cameraHeight,
            knobs.cameraFramesPerSecond};

        if (!camera.start(cameraConfig)) {
            servoBus->stopAll();
            return 1;
        }

        logger.info("body", "Waiting for camera exposure to settle");
        std::this_thread::sleep_for(knobs.cameraWarmupDuration);
        if (!camera.isRunning()) {
            servoBus->stopAll();
            return 1;
        }

        const bool scanSucceeded = head.runPhase0CircularScan(
            knobs.circularScanSteps, knobs.circularScanStepDuration);
        const bool servosStopped = servoBus->stopAll();
        if (!scanSucceeded) {
            camera.stop();
            logger.error("body", "Circular head scan failed");
            return 1;
        }

        const bool recordingSucceeded = camera.wait();
        if (recordingSucceeded) {
            logger.info("body", "Scan video saved to " + camera.outputPath());
        }
        return servosStopped && recordingSucceeded ? 0 : 1;
    }

    const bool movementSucceeded =
        runMode == RunMode::HardwareMotionTest
            ? head.runPhase0MotionTest(knobs.startupMoveDuration)
            : head.moveToNeutral(knobs.startupMoveDuration);
    if (!movementSucceeded) {
        logger.error("body", "Head command failed");
        servoBus->stopAll();
        return 1;
    }

    if (hardwareTest) {
        if (runMode == RunMode::HardwareNeutralTest) {
            logger.info("body", "Holding measured neutral for one second");
            std::this_thread::sleep_for(knobs.startupMoveDuration);
        }
        const bool stopped = servoBus->stopAll();
        logger.info("body", "Hardware test complete; head outputs disabled");
        return stopped ? 0 : 1;
    }

    logger.info("body", "Dry-run validation completed; no hardware was commanded");
    return servoBus->stopAll() ? 0 : 1;
}
