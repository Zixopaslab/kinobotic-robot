# Kinobotic · Kino robot head

Kino is a Raspberry Pi robot head that turns toward a face, listens for “Hey Kino” and displays a heartbeat that responds to speech. A local dashboard shows live video, manual head controls and object labels. Optional OpenAI services handle spoken conversations, visual questions and web searches.

[Hardware BOM](BOM.xlsx) · [Astra 6.3 setup](api_key.txt) · [Voice and display](02_Dashboard/voice/README.md) · [C++ controller](01_Body/README.md)

## Project map

| Folder | Contents |
| --- | --- |
| `01_Body/` | C++ servo bus, joint control, safety checks, camera recorder, CMake and unit tests |
| `02_Dashboard/` | Flask server, single-page HTML/CSS/JS dashboard, dual-stream camera, local detection, Astra client and tests |
| `02_Dashboard/head.cpp` | Motor process used by the dashboard. It links against the Body library and spaces servo steps by 24 ms. |
| `02_Dashboard/voice/` | Wake word, Realtime speech, visual questions, web lookup, startup scan, audio levels and heartbeat display |
| `03_Tools/` | Linux build, model download and test scripts, Windows SSH launchers and older diagnostic utilities |
| `04_Services/` | User service definitions for camera, voice and display. The two .conf files are alternatives for older installations. |

## Before connecting motors

The reference build uses a Compute Module 4, an IMX219 camera, a 3.4-inch 800 × 800 DSI panel and a PCA9685 at I²C address `0x40`. Channel 0 controls pitch and channel 1 controls yaw. See the BOM for purchase candidates and items that still require verification. Mechanical plans, third-party media, model binaries, recordings and credentials are excluded.

**Keep servo power disconnected during software setup.** The reference startup pose is 735 µs pitch and 1500 µs yaw. A different linkage can hit a mechanical stop at these values. Verify polarity, travel and clearance on your own assembly before enabling movement. Manual calibration can exceed automatic limits. The dashboard reports commanded positions and has no joint feedback. Keep an accessible hardware power disconnect.

The boot sequence can move the head without a browser. Review `02_Dashboard/startup_scan.py` and `02_Dashboard/head.cpp` together before changing automatic limits. This build uses pitch 500–1410 µs and yaw 685–2035 µs for autonomous tracking. The standalone C++ demos use their own configuration and should never run alongside the dashboard motor process.

## Build on the Pi

The reference machine runs 64-bit Raspberry Pi OS based on Debian 13 with Picamera2, I²C, PipeWire and an X11 desktop session. Run these steps as your normal Pi user on a fresh installation. The services expect `~/kino-view` to point to the dashboard. Keep any existing installation intact when evaluating a new checkout.

```sh
cd ~
git clone https://github.com/Zixopaslab/kinobotic-robot.git
cd kinobotic-robot
sudo apt update
sudo apt install -y build-essential cmake curl python3-venv python3-picamera2 python3-flask python3-requests python3-pygame python3-simplejpeg python3-numpy ffmpeg unzip pipewire-bin wireplumber
bash 03_Tools/build.sh
bash 03_Tools/models.sh
python3 -m venv --system-site-packages 02_Dashboard/env
02_Dashboard/env/bin/pip install opencv-python-headless==4.11.0.86
bash 03_Tools/test.sh
```

The model script checks YuNet and NanoDet downloads against the deployed SHA-256 digests. Review the upstream [OpenCV Zoo](https://github.com/opencv/opencv_zoo) model licenses. Tests use simulated motor commands and mocked API responses. Voice tests also run when its separate environment exists.

### Camera and local dashboard

Enable I²C and confirm the user can access video and I²C devices. Check the camera with `rpicam-hello --list-cameras` before starting Kino. The reference CM4 uses `dtoverlay=imx219` and `dtoverlay=vc4-kms-dsi-waveshare-panel,3_4_inch`. Use the correct overlays for your carrier and camera port.

```sh
cd ~/kinobotic-robot
ln -sT "$PWD/02_Dashboard" "$HOME/kino-view"
mkdir -p ~/.config/systemd/user
cp 04_Services/*.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user start kino-view
curl -fsS http://127.0.0.1:8765/astra/status
```

On your computer, first verify the Pi's SSH host key and configure key-based access. Replace `kino@kino.local` with your SSH host. Keep the forwarding terminal open.

```sh
ssh -N -T -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 kino@kino.local
```

Visit [the dashboard](http://127.0.0.1:8765/). The server accepts loopback requests only. Keep the port private. On Windows, set `KINO_HOST` or configure an SSH host alias, then run `03_Tools/Open-Kino.cmd` after a Pi restart. The SSH tunnel ends on shutdown.

- **Face** uses a 960 × 540 crop and detects faces at 384 × 216. Auto-follow requires a remembered pose or the startup sequence. A steady face can reacquire after loss.
- **Detect** labels objects locally. **Astra** sends selected frames to OpenAI. Setup and privacy details are in [api_key.txt](api_key.txt).
- **Full resolution** selects a slower 3280 × 2464 preview. The default preview favors smoothness.
- **Stop motors** or Escape cancels following and speech movements. Re-enable each feature separately. Stop the camera service with `systemctl --user stop kino-view`.

## Voice and the display

Read [the voice guide](02_Dashboard/voice/README.md) before enabling startup. Supply your own eight-second heartbeat video with audio at `~/Heart.mp4`. The display expects 240 frames of 800 × 800 YUV420 at 30 fps. Generate the local cache, wake greeting, farewell, startup intro and heartbeat clip before starting voice. Voice generation uses API credits. The display service already runs the waveform renderer. Leave legacy service overrides uninstalled.

The wake word runs locally. Active conversations use OpenAI Realtime. Visual voice questions use local labels until you explicitly allow a snapshot. Say “Goodbye” to end a conversation. The voice service can start the camera and display at login. Do not enable automatic startup until the motion path is clear.

## Troubleshooting

Check `systemctl --user status kino-view kino-voice heart-video` and `journalctl --user -u kino-view -n 40`. If the Pi serves video locally but the PC cannot connect, reopen the SSH tunnel. If the head stays still, check Auto-follow, the face box, servo power and travel indicators.

For a read-only live detector check, run `cd ~/kino-view` and then `env/bin/python ../03_Tools/check_video.py` from the physical checkout directory (`cd -P ~/kino-view`). The earlier `activate_idle.py` and `install_dashboard.py` migration scripts assume specific legacy staging directories. Do not use them on new installations.
