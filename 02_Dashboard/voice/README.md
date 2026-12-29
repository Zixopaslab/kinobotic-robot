# Kino voice on the Raspberry Pi

### Power-on sequence

On the first voice-service start of a Linux boot, kino_startup.py starts the
silent heart-video loop and kino-view. A saved boot ID prevents replay on a
service restart. Keep the startup pose (pitch 735 µs, yaw 1500 µs) clear on power-up.
The camera waits for a usable frame, then the head sweeps horizontally by
up to 110 µs either side of center. Four consecutive face detections switch
the head to face follow. It releases after five seconds without a face once
locked. The dashboard Stop motors button or Escape cancels motion.

The introduction plays locally before three seconds of heartbeat audio.
The wake detector starts after playback. A failed camera leaves the motors
off. Automatic following after boot operates without an open browser.
For installation, keep startup_scan.py with app.py and kino_startup.py
with kino_voice.py. Keep heart_display.py and speech_meter.py alongside them.
Use the bundled 04_Services/heart-video.service for new installs. Older
VLC installations can use heart-wave.conf as a drop-in instead.
prepare_intro.py extracts heartbeat.pcm
from ~/Heart.mp4 and makes a paid request only if intro.pcm is missing.

### Speech display

The 800 × 800 Pi panel plays the silent animation at its original 30 fps
timeline. Spoken playback sends timestamped 20 ms volume levels through
a private Unix socket. The display shrinks the heart and draws the recent
audio envelope underneath. The heartbeat clip bypasses the meter. Display
failure does not block speech. The renderer uses the camera environment's
OpenCV, NumPy and pygame. Recreate its 230,400,000-byte cache from the
original 8-second, 800 × 800, 30 fps video in ~/kino-view/voice with

```sh
cd ~/kino-view/voice
ffmpeg -nostdin -threads 1 -i ~/Heart.mp4 -an -vf "fps=30,scale=800:800" -frames:v 240 -pix_fmt yuv420p -threads 1 -f rawvideo -n heart800.yuv
test "$(stat -c %s heart800.yuv)" -eq 230400000
```

The voice assistant runs as the kino user, independently of the camera server.
Say **Hey Kino**, wait for **What can I do for you, sir?**, then speak.
The greeting is AI-generated. Say **Go to sleep** or **That's all, Kino** to end
the conversation. Saying **Goodbye** or **Goodbye Kino** during a listening
turn closes the connection, plays the cached line “Goodbye, sir. See you
soon.” from farewell.pcm, then returns to local wake detection. The silence
timeout still ends the conversation quietly. Kino speaks English unless
the user explicitly requests a different language.
Audio through the farewell may still be billed. Each wake starts a new session.
Silence ends the chat after
30 seconds by default. A session has a 15-minute maximum.

In standby the Pi recognizes words locally with Vosk. A wake match opens a
billable OpenAI Realtime connection. After the greeting, the Pi streams audio
during listening periods, including pauses. By default, it discards mic input
while generating and playing a reply and for 350 ms after playback drains.
Wait for Kino to finish before speaking. KINO_BARGE_IN=1 allows interruptions
but can cause the speaker to trigger the mic. False wakes are possible.
No user recordings or transcripts are saved to disk by this program. The last
assistant caption is held in memory during the session.

The default turn-taking mode uses the direct USB speaker and microphone.
Only interruption mode starts the extra echo-cancellation filter. Live replies
buffer 240 ms of speech before playback where available.

The camera server uses ../speech_motion.py to map speech levels to gentle
pitch nods. It does not process audio samples. Standalone nods require a
remembered pose within the calibrated range. Manual control and scanning take precedence.
Stop motors cancels the current nod. Uncheck **Nod and turn while speaking**
to disable nods for the camera service session.

The dashboard **End chat** returns to standby. **Turn mic off** persists across
restarts. Closing the browser or stopping the camera does not stop the voice service.

### Voice search and camera

Ask Kino to search the web or ask a question that needs current information.
The assistant can send one public query per turn to OpenAI web search.
Search and model charges apply. The dashboard shows clickable source links.
The web search tool receives no camera images. In Face mode the camera server
runs face and object detection locally. Only a face can steer the motors.

For visual questions, inspect_camera reads the latest frame. With the owner's
permission, the presence of ~/kino-view/voice/allow-voice-snapshots enables
one Astra snapshot per visual question. The file is checked on each call.
Remove that file to return to local labels only. No continuous video is sent.
Blank frames, unavailable feeds, and API errors return an explanation instead
of reusing the previous answer. Allow five seconds between Astra requests.

### Service commands on the Pi

```sh
systemctl --user status kino-voice
systemctl --user disable --now kino-voice
systemctl --user enable --now kino-voice
```

### Rebuild on this Pi

Use the existing Kino installation, API key and PipeWire session. This setup
uses the C-Media USB PnP microphone and default USB playback device. If the
microphone changes, compare its node name with the target in kino_voice.py
using `wpctl status -n`. The echo filter uses the default input and output.
Place this folder at ~/kino-view/voice alongside ../astra.py.

```sh
cd ~/kino-view/voice
python3 -m venv --system-site-packages venv
venv/bin/pip install vosk==0.3.45 websockets==15.0.1 requests
curl -fsSL https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip -o en.zip
unzip -qo en.zip
venv/bin/python test_voice.py
# Each missing clip uses paid API audio. Supply ~/Heart.mp4 before prepare_intro.py.
venv/bin/python greeting.py
venv/bin/python greeting.py --farewell
venv/bin/python prepare_intro.py
mkdir -p ~/.config/systemd/user
cp ~/kinobotic-robot/04_Services/kino-voice.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now kino-voice
```

The service starts with the Pi user session. Change KINO_SILENCE_SECONDS
in kino-voice.service, reload systemd and restart the voice service to adjust
the timeout. The separate install_dashboard.py is a one-time migration for
the earlier Astra dashboard build only.
