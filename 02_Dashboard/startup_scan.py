"""One bounded horizontal sweep at boot. No hardware access in this module."""
import os
from pathlib import Path

RUNTIME=Path(os.environ.get("XDG_RUNTIME_DIR","/run/user/"+str(os.getuid())))
SIGNAL=RUNTIME/"kino-start-scan"
BOOT=Path("/proc/sys/kernel/random/boot_id")
OWNER=object()
# Signed 5 µs offsets from 1500. The dashboard reverses the pitch sign.
HOME=(-153,0)
SPAN=[10,30]
# Raw steps. Leave 25 us at measured stops and respect a 500 us pulse floor.
MEASURED=((-239,-13),(-168,112))
TRAVEL=tuple((max(-200,lo+5),hi-5) for lo,hi in MEASURED)

def inside(position):
    return all(lo<=p<=hi for p,(lo,hi) in zip(position,TRAVEL))


def consume_request(t):
    if not SIGNAL.exists():
        return False
    try:
        boot,stamp=SIGNAL.read_text().split()
        SIGNAL.unlink()
        return boot==BOOT.read_text().strip() and 0<=t-float(stamp)<1.5
    except (OSError,ValueError):
        return False


class Sweep:
    def __init__(self,t):
        self.start=t
        self.locked=False
        self.last_seen=t
        self.targets=[22,-22,0]
        self.next_move=t+.4

    def advance(self,t,yaw,visible,steady):
        if self.locked:
            if visible:
                self.last_seen=t
            return "stop" if t-self.last_seen>5 else "track"
        if steady and visible:
            self.locked=True
            self.last_seen=t
            return "track"
        if t-self.start>=10:
            return "stop"
        if visible:
            self.next_move=t+.1
            return 0
        if t-self.start<.4:
            return 0
        if self.targets and yaw==self.targets[0]:
            self.targets.pop(0)
        if not self.targets:
            return 0 if t-self.start<8.5 else "stop"
        if t<self.next_move:
            return 0
        self.next_move=max(t,self.next_move+.075)
        return 1 if yaw<self.targets[0] else -1
