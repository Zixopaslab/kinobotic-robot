"""Map voiced syllables to temporary pitch and yaw offsets."""
import random
from collections import deque
import os
from pathlib import Path
import socket
import struct

SOCKET=Path(os.environ.get("XDG_RUNTIME_DIR","/run/user/"+str(os.getuid())))/"kino-nod.sock"
PACKET=struct.Struct("<Qdf")
OWNER=object()


class Nod:
    def __init__(self):
        self.sock=None
        self.queue=deque(maxlen=64)
        self.token=0
        self.blocked=None
        self.until=-1.
        self.beat=-10.
        self.depth=0
        self.offset=0
        self.yaw_offset=self.yaw_target=0
        self.direction=random.choice((-1,1))
        self.next_turn=0.
        self.turn_start=-10.
        self.turn=0

    def listen(self):
        SOCKET.unlink(missing_ok=True)
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
        self.sock.bind(str(SOCKET))
        SOCKET.chmod(0o600)
        self.sock.setblocking(False)

    def stop(self):
        self.blocked=self.token
        self.queue.clear()
        self.offset=0
        self.yaw_offset=self.yaw_target=0
        self.turn_start=-10.
        self.until=-1.

    def poll(self,t):
        if self.sock:
            for _ in range(64):
                try:
                    packet=self.sock.recv(64)
                except BlockingIOError:
                    break
                if len(packet)==PACKET.size:
                    token,stamp,rms=PACKET.unpack(packet)
                    if t-.4<stamp<t+.6 and -1<=rms<=1:
                        self.queue.append((token,stamp,rms))
        while self.queue and self.queue[0][1]<=t:
            token,stamp,rms=self.queue.popleft()
            if token==self.blocked:
                continue
            if token!=self.token:
                self.token=token
                self.beat=-10.
            if rms<0:
                self.until=-1.
                continue
            self.until=stamp+.38
            if rms>.038 and stamp-self.beat>1.05:
                self.beat=stamp
                self.depth=8 if rms>.085 else 7
                if stamp>=self.next_turn:
                    self.turn_start=stamp
                    self.turn=self.direction*random.randint(4,6)
                    self.direction*=-1
                    self.next_turn=stamp+random.uniform(2.,3.3)
        elapsed=t-self.turn_start
        self.yaw_target=0
        if t<=self.until and 0<=elapsed<1.4:
            self.yaw_target=round(self.turn*min(1.,elapsed/.5,(1.4-elapsed)/.55))
        age=t-self.beat
        if t>self.until or not 0<=age<.88:
            return 0
        # Give a 7–8 fps control loop time for four two-step updates.
        return round(self.depth*min(1.,age/.31,(.88-age)/.34))
