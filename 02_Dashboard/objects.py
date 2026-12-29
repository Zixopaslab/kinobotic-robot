"""Local NanoDet (OpenCV Zoo, COCO 80) object detection."""
import threading
from time import monotonic
import logging
import cv2 as cv
import numpy as np

LABELS = ("person|bicycle|car|motorcycle|airplane|bus|train|truck|boat|traffic light|"
          "fire hydrant|stop sign|parking meter|bench|bird|cat|dog|horse|sheep|cow|"
          "elephant|bear|zebra|giraffe|backpack|umbrella|handbag|tie|suitcase|frisbee|"
          "skis|snowboard|sports ball|kite|baseball bat|baseball glove|skateboard|surfboard|"
          "tennis racket|bottle|wine glass|cup|fork|knife|spoon|bowl|banana|apple|sandwich|"
          "orange|broccoli|carrot|hot dog|pizza|donut|cake|chair|couch|potted plant|bed|"
          "dining table|toilet|TV|laptop|mouse|remote|keyboard|cell phone|microwave|oven|"
          "toaster|sink|refrigerator|book|clock|vase|scissors|teddy bear|hair drier|toothbrush").split("|")


class Detector:
    def __init__(self):
        self.net = cv.dnn.readNet("objects.onnx")

    def detect(self, image):
        h,w = image.shape[:2]
        scale = 416/max(h,w)
        a,b = round(w*scale),round(h*scale)
        dx,dy = (416-a)//2,(416-b)//2
        square = np.zeros((416,416,3),np.float32)
        square[dy:dy+b,dx:dx+a] = cv.resize(image,(a,b))[:,:,::-1]
        square -= (103.53,116.28,123.675)
        square /= (57.375,57.12,58.395)
        self.net.setInput(cv.dnn.blobFromImage(square))
        outputs = self.net.forward(self.net.getUnconnectedOutLayersNames())
        boxes,scores,classes = [],[],[]
        for stride,probs,offsets in zip((8,16,32),outputs[::2],outputs[1::2]):
            conf = probs[0].max(axis=1)
            idx = np.flatnonzero(conf>=.35)
            if not len(idx):
                continue
            logits = offsets[0,idx].reshape(-1,4,8)
            weights = np.exp(logits-logits.max(axis=2,keepdims=True))
            dist = stride*(weights @ np.arange(8,dtype=np.float32))/weights.sum(axis=2)
            for j,(l,t,r,bottom) in zip(idx,dist):
                row,col = divmod(int(j),416//stride)
                cx = (col+.5)*stride-.5-dx
                cy = (row+.5)*stride-.5-dy
                x,y = max(0,round((cx-l)/scale)),max(0,round((cy-t)/scale))
                x2,y2 = min(w,round((cx+r)/scale)),min(h,round((cy+bottom)/scale))
                if min(x2-x,y2-y)<20:
                    continue
                boxes.append([x,y,x2-x,y2-y])
                scores.append(float(conf[j]))
                classes.append(int(probs[0,j].argmax()))
        if not boxes:
            return []
        keep = cv.dnn.NMSBoxesBatched(boxes,scores,classes,.35,.5)
        # Suppress duplicate competing labels on almost identical boxes.
        keep = [keep[i] for i in cv.dnn.NMSBoxes([boxes[j] for j in keep],
                                                 [scores[j] for j in keep],.35,.78)]
        return [dict(box=boxes[i],label=LABELS[classes[i]],score=round(scores[i],2))
                for i in keep[:12]]


def confirmed(items, history):
    """Keep strong detections and require a repeat for uncertain labels."""
    def overlaps(a,b):
        x,y,w,h = a
        u,v,r,s = b
        common = max(0,min(x+w,u+r)-max(x,u))*max(0,min(y+h,v+s)-max(y,v))
        return common > .25*(w*h+r*s-common)
    stable=[]
    for item in items:
        if item["score"]>=.6 or any(
            prev["label"]==item["label"] and overlaps(prev["box"],item["box"])
            for frame in history for prev in frame
        ):
            stable.append(item)
    return stable


class Scanner:
    """Only one inference in flight. Never queue frames behind a slow prediction."""
    def __init__(self):
        self.event = threading.Event()
        self.epoch = 0
        self.result = None
        self.error = False
        self.next_scan = 0
        threading.Thread(target=self.run,daemon=True).start()

    def reset(self):
        self.epoch += 1
        self.next_scan = 0
        self.result = None

    def scan(self,img,seq,interval=0):
        if not self.event.is_set() and not self.error and monotonic()>=self.next_scan:
            self.next_scan=monotonic()+interval
            self.job = (self.epoch,seq,monotonic(),img.copy())
            self.event.set()
        r = self.result
        if r and r[0]==self.epoch and monotonic()-r[2]<1.2:
            return r[1],r[3]
        return None,[]

    def run(self):
        try:
            model = None
            history = []
            last_epoch = None
            while True:
                self.event.wait()
                epoch,seq,start,img = self.job
                if model is None:
                    model = Detector()
                if epoch!=last_epoch:
                    history.clear()
                    last_epoch=epoch
                found=model.detect(img)
                self.result = (epoch,seq,start,confirmed(found,history))
                history = history[-1:]+[found]
                self.event.clear()
        except Exception:
            self.error = True
            logging.exception("Automatic object detection unavailable")
