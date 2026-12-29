"""Read-only live-frame check. Does not change the dashboard or servo state."""
import time
import cv2 as cv
import numpy as np
import requests
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"02_Dashboard"))
from objects import Detector, confirmed

cv.setNumThreads(2)
model = Detector()
history = []
for _ in range(4):
    r = requests.get("http://127.0.0.1:8765/frame", timeout=3)
    r.raise_for_status()
    image = cv.imdecode(np.frombuffer(r.content, np.uint8), cv.IMREAD_COLOR)
    start = time.monotonic()
    raw = model.detect(image)
    items = confirmed(raw, history)
    history = history[-1:] + [raw]
    for item in items:
        x,y,w,h = item["box"]
        assert 0<=x<x+w<=image.shape[1] and 0<=y<y+h<=image.shape[0]
        assert .35<=item["score"]<=1
    print(round(time.monotonic()-start,3), [(d["label"],d["score"]) for d in items])
