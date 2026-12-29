"""Forward timestamped RMS levels only, never samples, to Kino's display."""
import asyncio
import math
import os
from pathlib import Path
import socket
import struct
import time
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from speech_motion import SOCKET as NOD, PACKET

SOCKET = Path(os.environ.get("XDG_RUNTIME_DIR", "/run/user/"+str(os.getuid())))/"kino-wave.sock"
LEVEL=struct.Struct("<df")


class Meter:
    def __init__(self):
        self.s=None
        self.end=0.
        self.token=time.monotonic_ns()
        if SOCKET.exists() or NOD.exists():
            self.s=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
            self.s.setblocking(False)

    def emit(self,when,level):
        if self.s:
            try:
                self.s.sendto(LEVEL.pack(when,level),str(SOCKET))
            except OSError:
                pass  # a stopped or overloaded display must not break speech
            try:
                self.s.sendto(PACKET.pack(self.token,when,level),str(NOD))
            except OSError:
                pass

    async def feed(self,pcm):
        if not self.s:
            return
        # pw-play takes 24 kHz mono s16 PCM. Queue a short lead for PipeWire
        # instead of animating from the rate at which the API returns data.
        t=time.monotonic()
        if self.end<t:
            self.end=t+.13
        for pos in range(0,len(pcm),960):
            samples=memoryview(pcm)[pos:pos+960].cast("h")
            rms=math.sqrt(sum(x*x for x in samples)/len(samples))/32768
            self.emit(self.end,rms)
            self.end+=len(samples)/24000
        delay=self.end-time.monotonic()-.24
        if delay>0:
            await asyncio.sleep(delay)

    def finish(self):
        if self.s:
            self.emit(time.monotonic(),-1.)
            self.s.close()
            self.s=None
