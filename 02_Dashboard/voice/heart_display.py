"""800-square Kino face. Match the original 30 fps loop to monotonic time."""
from collections import deque
import math
import os
from pathlib import Path
import socket
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT","1")
import cv2 as cv
import numpy as np
import pygame
from speech_meter import SOCKET, LEVEL

ROOT=Path(__file__).resolve().parent
cv.setNumThreads(1)
N=800

class Pulse:
    def __init__(self):
        self.queue=deque(maxlen=64)
        self.history=deque([0.]*33,maxlen=33)
        self.last=-1.
        self.blend=0.
        self.prev=time.monotonic()
        self.peak=0.

    def receive(self,sock,t):
        for _ in range(80):
            try:
                msg=sock.recv(64)
            except BlockingIOError:
                break
            if len(msg)!=LEVEL.size:
                continue
            stamp,rms=LEVEL.unpack(msg)
            if not t-1<stamp<t+1:
                continue
            if rms<0:
                self.queue.clear()
                self.last=-1.
            elif 0<=rms<=1:
                self.queue.append((stamp,rms))
        while self.queue and self.queue[0][0]<=t:
            stamp,rms=self.queue.popleft()
            if self.last<0:
                self.history=deque([0.]*33,maxlen=33)
                self.peak=0.
            self.last=stamp
            power=min(1.,math.log1p(max(0.,rms-.002)*90)/3.1)
            self.peak=max(power,self.peak*.79)
            self.history.appendleft(self.peak)
        dt=max(0,min(.08,t-self.prev))
        self.prev=t
        self.blend=max(0.,min(1.,self.blend+dt*(4.5 if t-self.last<.28 else -4.5)))


class Screen:
    def __init__(self):
        self.video=np.memmap(ROOT/"heart800.yuv",dtype=np.uint8,mode="r",shape=(240,1200,800))
        self.pixels=np.empty((800,800,4),np.uint8)
        self.small=np.empty((600,400),np.uint8)
        self.background=np.empty_like(self.pixels)
        self.background[:,:,3]=255
        self.bars=[]
        for i in range(-32,33):
            x=400+10*i
            r=abs(i)/32
            color=tuple(round(a+(b-a)*r**.80) for a,b in zip((57,30,217),(143,101,28)))
            self.bars.append((x,abs(i),color,(1-r**2)**.65))

    def render(self,index,pulse):
        frame=self.video[index%240]
        if pulse.blend<1:
            cv.cvtColor(frame,cv.COLOR_YUV2BGRA_I420,dst=self.pixels)
        if pulse.blend<=0:
            return self.pixels
        u=pulse.blend**2*(3-2*pulse.blend)
        size=round(N-400*u)
        x=(N-size)//2
        y=0
        out=self.background
        if pulse.blend==1:
            # Scale in YUV so that only the central 400-square area needs RGB.
            for src,dst in ((frame[:800],self.small[:400]),
                            (frame[800:1000].reshape(400,400),self.small[400:500].reshape(200,200)),
                            (frame[1000:].reshape(400,400),self.small[500:].reshape(200,200))):
                cv.resize(src,(dst.shape[1],dst.shape[0]),dst=dst,interpolation=cv.INTER_LINEAR)
            cv.cvtColor(self.small,cv.COLOR_YUV2BGRA_I420,dst=out[:400,200:600])
        else:
            cv.resize(self.pixels,(size,size),dst=out[:size,x:x+size])
        # Sample inside the dark encoded border to continue the pale backdrop.
        if x:
            out[:size,:x+8]=out[:size,x+8:x+9]
        right=N-x-size
        if right:
            out[:size,x+size-8:]=out[:size,x+size-9:x+size-8]
        bottom=y+size
        # Fade the shadow into a pale ice background under the equalizer.
        if bottom<N-1:
            n=min(75,N-bottom)
            for j in range(n):
                k=(j+1)/n
                cv.addWeighted(out[bottom-1],1-k,self.ice,k,0,dst=out[bottom+j])
            out[bottom+n:]=(249,244,240,255)
        cy=round(948-400*u)
        if cy<N+100:
            for bx,i,color,taper in self.bars:
                a=pulse.history[i]
                h=round(3+102*taper*a)
                cv.line(out,(bx,cy-h),(bx,cy+h),(*color,255),5,cv.LINE_AA)
        return out

    ice=np.full((800,4),(249,244,240,255),np.uint8)


def main():
    os.environ.setdefault("SDL_VIDEO_WINDOW_POS","0,0")
    pygame.display.init()
    display=pygame.display.set_mode((N,N),pygame.FULLSCREEN)
    pygame.mouse.set_visible(False)
    screen=Screen()
    pulse=Pulse()
    clock=pygame.time.Clock()
    with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as sock:
        SOCKET.unlink(missing_ok=True)
        sock.bind(str(SOCKET))
        SOCKET.chmod(0o600)
        sock.setblocking(False)
        start=time.monotonic()
        previous=None
        while True:
            pygame.event.pump()
            t=time.monotonic()
            pulse.receive(sock,t)
            frame=int((t-start)*30)
            if frame!=previous:
                img=screen.render(frame,pulse)
                surface=pygame.image.frombuffer(img.data,(N,N),"BGRA")
                display.blit(surface,(0,0))
                pygame.display.flip()
                previous=frame
            clock.tick(60)


if __name__=="__main__":
    main()
