"""On-demand full-sensor preview, independent of motion and analysis."""
import logging
import threading
from time import monotonic
import cv2 as cv
import numpy as np
from picamera2 import MappedArray
from libcamera import ColorSpace
import simplejpeg

FULL=(3280,2464)
LOW=(960,720)
# OpenCV's I420 conversion expects video levels, while sYCC uses full levels.
Y_RANGE=np.rint(16+np.arange(256)*219/255).astype(np.uint8)
C_RANGE=np.rint(128+(np.arange(256)-128)*224/255).astype(np.uint8)


def configure(camera):
    camera.configure(camera.create_video_configuration(
        main={"size":FULL,"format":"YUV420"},
        lores={"size":LOW,"format":"YUV420"},
        colour_space=ColorSpace.Sycc(),queue=True,buffer_count=4,
        controls={"FrameRate":15}))
    if camera.stream_configuration("main")["size"]!=FULL:
        raise RuntimeError("Unexpected main stream size")


def tracking_frame(req):
    # Keep the centre 16:9 region for all existing vision consumers.
    with MappedArray(req,"lores") as m:
        video=np.empty_like(m.array)
        cv.LUT(m.array[:720],Y_RANGE,dst=video[:720])
        cv.LUT(m.array[720:],C_RANGE,dst=video[720:])
        return cv.cvtColor(video,cv.COLOR_YUV2BGR_I420)[90:630]


def jpeg(req):
    w,h=FULL
    with MappedArray(req,"main") as m:
        stride=m.array.shape[1]
        y=m.array[:h,:w]
        u,v=m.array[h:].reshape(2,h//2,stride//2)[:,:,:w//2]
        return simplejpeg.encode_jpeg_yuv_planes(y,u,v,quality=78,fastdct=True)


class Preview:
    def __init__(self):
        self.latest=None
        self.wanted_until=self.next_frame=0.
        self.pending=None
        self.busy=threading.Event()
        threading.Thread(target=self.encode,daemon=True).start()

    def offer(self,req,state):
        t=monotonic()
        if t>self.wanted_until or t<self.next_frame or self.busy.is_set():
            return
        self.next_frame=t+.24
        req.acquire()
        self.pending=(req,state.copy(),t)
        self.busy.set()

    def encode(self):
        while True:
            self.busy.wait()
            req,state,t=self.pending
            try:
                self.latest=(jpeg(req),state,t)
            except Exception:
                logging.exception("Preview unavailable")
                self.next_frame=monotonic()+5
            finally:
                req.release()
                self.pending=None
                self.busy.clear()
