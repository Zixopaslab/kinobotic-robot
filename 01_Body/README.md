# Kino Ver1 Body Controller

This directory contains the C++ body-control foundation for Phase 0. It starts
in dry-run mode. Real Raspberry Pi/PCA9685 output requires an explicit command.

## Design decisions

- `main.cpp` only creates and connects modules; control logic belongs in classes.
- `Servo` represents one configured joint, not one servo brand.
- `ServoConfig` contains the joint-specific channel, direction, model, and limits.
- `IServoBus` separates safe joint behavior from a hardware controller protocol.
- `DryRunServoBus` records commands without moving hardware.
- `Pca9685ServoBus` controls the Raspberry Pi PCA9685 through `/dev/i2c-1`.
- Future drivers such as `RtRobotServoBus` or `DynamixelServoBus` implement
  `IServoBus`; they do not require duplicating the `Servo` class.
- `Logger` supports separate logging levels for modules such as `body`, `servo`,
  `servo_bus`, `voice`, and `camera`.
- `Knobs` contains normal tuning values such as module log levels and startup
  command duration.
- `SafetyPolicy` contains boundaries that normal tuning must not weaken, such as
  valid controller channels, absolute pulse limits, maximum duration, and the
  Phase 0 prohibition on real hardware output.

The measured head configuration is:

- PCA9685 address `0x40`, approximately 50 Hz
- channel 0: MG995 head pitch; 1450 us backward, 1500 us center, 1550 us forward
- channel 1: MG995 head yaw; 1450 us left, 1500 us center, 1550 us right

These are only the initial measured Phase 0 limits, not the servos' full ranges.

## Intended module boundaries

```text
Application coordinator
├── Body
│   ├── Head
│   ├── Torso
│   ├── Arm
│   ├── Hand
│   └── Leg
├── Voice service
├── Camera/perception service
└── Shared logging and configuration

Body part
└── one or more Servo instances
    └── IServoBus
        ├── DryRunServoBus
        └── Pca9685ServoBus
```

Voice and camera should remain separate services rather than becoming methods on
the body controller. A later coordinator can exchange high-level commands such
as `look_at`, `gesture`, `stand`, or `stop` between them.

## Build and test

```bash
cmake -S 01_Body -B 01_Body/build
cmake --build 01_Body/build
ctest --test-dir 01_Body/build --output-on-failure
./01_Body/build/kino_body
```

Expected executable output includes `DRY RUN`. On the Raspberry Pi, the only
currently enabled real-hardware operation centers both head servos for one
second and then disables every PCA9685 output:

```bash
./01_Body/build/kino_body --hardware-neutral-test
```

After the neutral test succeeds, this explicit command performs the measured
small-range motion test. It moves only one axis at a time and disables all
outputs when finished:

```bash
./01_Body/build/kino_body --hardware-motion-test
```

The camera-and-head demonstration starts a timestamped 720p MP4 recording,
waits two seconds for camera exposure to settle, traces a 48-point circle using
only the measured Phase 0 head range, returns to center, and disables every
PCA9685 output. Videos are stored in `/home/kino/Videos/Kino`:

```bash
./01_Body/build/kino_body --hardware-camera-circle-test
```

Historical build note: the Waveshare CM4-IO-BASE-B used in this test had reversed `CAM0`/`CAM1` silkscreen labels. With
the camera plugged into the connector physically labelled `CAM0`, the working
Bookworm configuration uses `dtoverlay=imx219,cam1`.

Before running it, keep the servo power switch within reach and ensure the head
linkages can safely reach the measured center. Stop power immediately if a servo
hits a mechanical limit, buzzes continuously, or becomes hot.
