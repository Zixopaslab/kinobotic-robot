"""Local power-on sequence. Never called by the wake phrase."""
import asyncio
import json
import os
from pathlib import Path
import requests
from startup_scan import BOOT, SIGNAL
from speech_meter import SOCKET as DISPLAY_SOCKET
from time import monotonic

ROOT=Path(__file__).resolve().parent
MARKER=ROOT/"last-intro-boot"
INTRO="Hello there! My name is Kino. I'm here to serve you, whatever you need. As long as my heart is beating, I'm alive."


def claim_boot():
    boot=BOOT.read_text().strip()
    if MARKER.exists() and MARKER.read_text().strip()==boot:
        return False
    temp=MARKER.with_suffix(".next")
    temp.write_text(boot)
    os.replace(temp,MARKER)
    return True


async def command(*args):
    proc=await asyncio.create_subprocess_exec(*args,stdout=asyncio.subprocess.DEVNULL,
                                              stderr=asyncio.subprocess.DEVNULL)
    try:
        return await asyncio.wait_for(proc.wait(),3)==0
    except TimeoutError:
        proc.kill()
        await proc.wait()
        return False


def camera():
    try:
        r=requests.get("http://127.0.0.1:8765/frame",timeout=.65,allow_redirects=False)
        if r.status_code==200:
            return json.loads(r.headers["X-State"])
    except (requests.RequestException,ValueError,KeyError):
        pass
    return {}


async def start_hardware():
    await command("systemctl","--user","start","--no-block","heart-video","kino-view")
    deadline=monotonic()+25
    while monotonic()<deadline:
        state=await asyncio.to_thread(camera)
        if (state and not state.get("black") and not state.get("flat") and state["seq"]>=5
            and DISPLAY_SOCKET.exists()
            and await command("systemctl","--user","is-active","--quiet","heart-video")
            and await command("wpctl","get-volume","@DEFAULT_AUDIO_SINK@")):
            if state.get("armed") or state.get("remembered") or state.get("mode")!="face":
                return
            temp=SIGNAL.with_suffix(".next")
            temp.write_text(BOOT.read_text().strip()+" "+str(monotonic()))
            os.replace(temp,SIGNAL)
            try:
                for _ in range(12):
                    await asyncio.sleep(.08)
                    if not SIGNAL.exists():
                        break
            finally:
                SIGNAL.unlink(missing_ok=True)
            return
        await asyncio.sleep(.5)
    print("Startup scan skipped: camera, display or audio not ready",flush=True)


async def introduction(voice,play,play_beat=None):
    if not claim_boot():
        return
    voice.state="Starting camera"
    try:
        intro=(ROOT/"intro.pcm").read_bytes()
        beat=(ROOT/"heartbeat.pcm").read_bytes()
        if not intro or len(beat)!=144000:
            raise ValueError("Incomplete startup clips")
        await start_hardware()
        voice.state="Introducing Kino"
        voice.caption=INTRO
        await play(intro)
        voice.caption=""
        voice.state="Heartbeat"
        await (play_beat or play)(beat)
        await asyncio.sleep(.35)
    finally:
        voice.caption=""
        voice.state="Starting"
