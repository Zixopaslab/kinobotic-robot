"""One-time greeting generation. Sends fixed text only. Requires API credit."""
import sys
import asyncio
import base64
import json
import re
from kino_voice import ROOT, URL, connect, credential, settings

async def generate():
    key=credential()
    if not key:
        raise SystemExit("Configure the Kino API key first.")
    farewell=sys.argv[1:]==["--farewell"]
    target=ROOT/("farewell.pcm" if farewell else "welcome.pcm")
    phrase="Goodbye, sir. See you soon." if farewell else "What can I do for you, sir?"
    if target.exists():
        raise SystemExit("Greeting already installed.")
    async with connect(URL,additional_headers={"Authorization":"Bearer "+key}) as ws:
        await ws.send(json.dumps(settings()))
        audio=bytearray()
        transcript=""
        async with asyncio.timeout(30):
            while True:
                event=json.loads(await ws.recv())
                kind=event["type"]
                if kind=="session.updated":
                    await ws.send(json.dumps({"type":"response.create","response":{
                        "instructions":"Say exactly this one sentence in a warm welcoming English voice, with no other words: "+phrase}}))
                elif kind=="response.output_audio.delta":
                    audio.extend(base64.b64decode(event["delta"]))
                elif kind=="response.output_audio_transcript.done":
                    transcript=event["transcript"]
                elif kind=="error":
                    raise SystemExit("Check Realtime access and billing.")
                elif kind=="response.done":
                    if (not audio or event["response"]["status"]!="completed" or
                        re.findall("[a-z]+",transcript.lower())!=re.findall("[a-z]+",phrase.lower())):
                        raise SystemExit("Unexpected greeting. Nothing saved.")
                    with target.open("xb") as f:
                        f.write(audio)
                    break

if __name__=="__main__":
    asyncio.run(generate())
