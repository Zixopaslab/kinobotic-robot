"""Generate just the fixed intro once. Never reads mic or camera data."""
import asyncio
import base64
import json
import re
import subprocess
from pathlib import Path
from kino_voice import ROOT, URL, connect, credential

INTRO = ("Hello there! My name is Kino. I'm here to serve you, whatever you need. "
         "As long as my heart is beating, I'm alive.")

def extract_beat():
    pcm=subprocess.check_output(["ffmpeg","-nostdin","-loglevel","error","-i",
        str(Path.home()/"Heart.mp4"),"-vn","-t","3","-af",
        "afade=t=in:d=0.05,afade=t=out:st=2.75:d=0.25",
        "-ar","24000","-ac","1","-f","s16le","-"])
    if len(pcm)!=144000 or not any(pcm):
        raise RuntimeError("Expected three seconds of heartbeat audio")
    (ROOT/"heartbeat.pcm").write_bytes(pcm)

async def prepare():
    extract_beat()
    target=ROOT/"intro.pcm"
    if target.exists():
        return
    async with connect(URL,additional_headers={"Authorization":"Bearer "+credential()}) as ws:
        audio=bytearray()
        transcript=""
        async with asyncio.timeout(35):
            while True:
                e=json.loads(await ws.recv())
                kind=e["type"]
                if kind=="session.created":
                    await ws.send(json.dumps({"type":"session.update","session":{"type":"realtime",
                        "audio":{"output":{"voice":"cedar"}}}}))
                elif kind=="session.updated":
                    await ws.send(json.dumps({"type":"response.create","response":{
                        "instructions":"Use a warm friendly natural voice. Pronounce Kino as KEE-no. Say exactly the following, and nothing else: "+INTRO}}))
                elif kind=="response.output_audio.delta":
                    audio.extend(base64.b64decode(e["delta"]))
                elif kind=="response.output_audio_transcript.done":
                    transcript=e["transcript"]
                elif kind=="error":
                    raise SystemExit(e["error"].get("code"))
                elif kind=="response.done":
                    print(transcript, len(audio)/48000)
                    norm=lambda s: re.sub("[^a-z]","",s.lower())
                    if not audio or e["response"]["status"]!="completed" or norm(transcript)!=norm(INTRO):
                        raise SystemExit("Unexpected greeting")
                    with target.open("xb") as f:
                        f.write(audio)
                    break

if __name__=="__main__":
    asyncio.run(prepare())
