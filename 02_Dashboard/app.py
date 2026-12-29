import json
from collections import deque
import astra
import logging
import os
import socket
from pathlib import Path
import struct
import subprocess
import threading
from time import monotonic as now

import cv2 as cv
import numpy as np
from flask import Flask, abort, request, Response, send_file
from objects import Scanner
import startup_scan as boot
import speech_motion as motion

cv.setNumThreads(2)
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096
lock = threading.RLock()
W, H = 960, 540
state = dict(mode="face", box=None, fps=0, seq=0, message="", flip=False,
             pitch=-1, yaw=1, armed=False, manual=False, position=[0,0], calibration=True,
             independent_axes=True, step_sizes=[1,2,5,10], manual_travel="direct",
             relative_follow=True, searching=False, face_resume=True,
             edge_follow=True, recovering=False, at_limit="", span=[10,10],
             held_start=True, remembered=False, objects=[], detected_seq=None,
             detector_error=False, detection_only=True, astra_available=True)
pose_file = Path(os.environ.get("XDG_RUNTIME_DIR", "/run/user/"+str(os.getuid()))) / "kino-last-pose.json"
settle_until = 0


def load_pose():
    state.update(position=list(boot.HOME),remembered=False)
    try:
        values = json.loads(pose_file.read_text())
        if (isinstance(values,list) and len(values)==2 and
                all(type(x)==int and 0<1500+x*5<20000 for x in values)):
            state.update(position=values, remembered=True)
    except (OSError,ValueError):
        pass
LOCK_FRAMES = 4
RANGES = ((10,20,30),(10,30,60,90))


class Steering:
    def __init__(self, position, span, recovery):
        self.origin = position.copy()
        self.span = span
        self.bounds=[(p-r,p+r) for p,r in zip(position,span)]
        self.profile = -126+4*RANGES[0].index(span[0])+RANGES[1].index(span[1])
        self.recovery = recovery
        self.last_move = self.seen = -10.
        self.edge = [0,0]
        self.remaining = [0,0]
        self.previous = [0,0]

    def command(self, errors, position, t):
        # A missing detection can be a blink. Continue only after consecutive
        # detections near the same edge, with a time and distance budget.
        desired = [0,0]
        if errors is not None:
            self.seen = t
            for i,e in enumerate(errors):
                sign = 1 if e>0 else -1
                near_edge = abs(e)>=(48 if i==0 else 54)
                self.edge[i] = sign if near_edge and self.previous[i]*sign>=38 else 0
                self.remaining[i] = (4 if i==0 else 10) if self.edge[i] else 0
                # Slow close to the target to avoid oscillation.
                speed = sum(abs(e)>=cut for cut in ((9,42) if i==0 else (7,23,43,63)))
                desired[i] = sign*speed
            self.previous = list(errors)
        elif self.recovery and t-self.seen<.45:
            desired = [self.edge[i]*min(self.remaining[i],i+1) for i in range(2)]
        else:
            self.previous = [0,0]
        moves = [0,0]
        blocked = []
        for i,d in enumerate(desired):
            lo,hi=self.bounds[i]
            target = max(lo,min(hi,position[i]+d))
            if target==position[i] and d:
                blocked.append(("pitch","yaw")[i])
            if t-self.last_move>=.05:
                moves[i] = target-position[i]
                if errors is None:
                    self.remaining[i] -= abs(moves[i])
        if any(moves):
            self.last_move = t
        packet = struct.pack("bb",self.profile,(moves[0]+4)*9+moves[1]+4)
        return packet, moves, ", ".join(blocked)


steering = None
startup = None
nod=motion.Nod()
nod_target=0
state.update(nodding=False,nods=True,auto_follow=True,travel=boot.TRAVEL)


def calibrated(position):
    control=Steering(position,boot.SPAN,False)
    control.profile=-114
    control.bounds=boot.TRAVEL
    return control
pending = 0
last_step = 0
latest = None
preview = None
snapshots = deque(maxlen=36)
stamp = 0
worker = None
owner = None
lease = 0
last_seen = 0
acquired = 0
scanner = None
previous = None
detector = cv.FaceDetectorYN.create("face.onnx", "", (384,224), 0.70, 0.3, 100)


def face(img, old):
    small = cv.resize(img, (384,216),interpolation=cv.INTER_LINEAR)
    _, found = detector.detect(cv.copyMakeBorder(small,0,8,0,0,cv.BORDER_CONSTANT))
    if found is None:
        return None
    boxes = [tuple(round(float(x)*2.5) for x in row[:4]) for row in found]
    if old:
        def distance(b):
            return np.hypot(b[0]+b[2]/2-old[0]-old[2]/2,
                            b[1]+b[3]/2-old[1]-old[3]/2)
        b = min(boxes, key=distance)
        if distance(b) > max(110, old[2]):
            return None
        return b
    return max(boxes, key=lambda b:b[2]*b[3])


def start_motor(position):
    return subprocess.Popen(["./head","--pose",*map(str,position)],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)


def release(message=""):
    global worker, owner, pending, steering, startup
    startup=None
    nod.stop()
    state.update(nodding=False)
    state.update(boot_scan=False,boot_follow=False)
    steering = None
    state.update(recovering=False,at_limit="")
    pending = 0
    state.update(armed=False,manual=False,searching=False,message=message)
    owner = None
    if worker:
        worker.stdin.close()
        try:
            code = worker.wait(timeout=.65)
            if code:
                state["message"] = "Check servo controller and power"
            elif __name__=="__main__":
                try:
                    # A stop can interrupt a multi-step move before its target.
                    pitch,yaw=map(int,worker.stdout.read(64).split())
                    if not all(0<1500+5*p<20000 for p in (pitch,yaw)):
                        raise ValueError
                    state["position"]=[pitch,yaw]
                    pose_file.write_text(json.dumps(state["position"]))
                except (ValueError,OSError):
                    state["message"]="Could not save the last command"
        except subprocess.TimeoutExpired:
            state["message"] = "Check servo power switch"
        finally:
            worker.stdout.close()
        worker = None
    if state["message"]:
        state["auto_follow"]=False
        if state["message"]!=message or message=="Servo controller unavailable":
            state["nods"]=False


def begin_boot_scan(t):
    global worker, owner, steering, startup, lease, settle_until
    if (not state["auto_follow"] or owner or worker or state["armed"] or state["remembered"]
            or state["mode"]!="face" or state.get("black") or state.get("flat")):
        return
    position=list(boot.HOME)
    worker=start_motor(position)
    startup=boot.Sweep(t)
    steering=calibrated(position)
    owner=boot.OWNER
    lease=t+.85
    settle_until=t+.35
    state.update(position=position,span=boot.SPAN,armed=True,manual=False,remembered=True,
                 boot_scan=True,boot_follow=False,searching=True,message="")


def auto_follow(t,box):
    global worker,owner,steering,startup,lease,settle_until
    if (not state["auto_follow"] or state["mode"]!="face" or not box
            or acquired<LOCK_FRAMES or not state["remembered"] or state["manual"]
            or state.get("black") or state.get("flat") or owner not in (None,motion.OWNER)):
        return
    speaking=owner is motion.OWNER
    position=steering.origin if speaking else state["position"]
    if not boot.inside(position):
        state.update(auto_follow=False,message="Move inside calibrated travel before enabling automatic motion.")
        return
    if speaking:
        if t>lease or worker.poll() is not None:
            return
    else:
        if worker or state["armed"]:
            return
        worker=start_motor(position)
    steering=calibrated(position)
    startup=boot.Sweep(t)
    startup.locked=True
    owner=boot.OWNER
    lease=t+.85
    settle_until=t if speaking else t+.25
    state.update(armed=True,boot_scan=False,boot_follow=True,searching=False,
                 span=boot.SPAN,message="")


def speech_tick(t):
    global owner,worker,lease,steering,nod_target
    nod_target=nod.poll(t) if state["nods"] else 0
    if not state["nods"] or state.get("black") or state.get("boot_scan"):
        nod_target=0
        nod.yaw_target=0
        return
    if state["manual"]:
        # Keep the dashboard lease and the same controller while holding.
        pitch,yaw=state["position"]
        if (pending or t-last_step<1.2 or not state["remembered"]
                or not boot.inside([pitch-nod.offset,yaw-nod.yaw_offset])):
            nod_target=0
            nod.yaw_target=0
        return
    if owner is None and worker is None and nod_target and state["remembered"]:
        # No implicit homing or movement at an arbitrary calibration endpoint.
        position=state["position"]
        if not boot.inside(position):
            return
        worker=start_motor(position)
        steering=calibrated(position)
        owner=motion.OWNER
        lease=t+.8
        state.update(armed=True,nodding=True)


def follow(box):
    global worker, pending, lease
    if not state["armed"]:
        return
    if now() > lease or (worker and worker.poll() is not None):
        release("Follow stopped • connection or controller timeout")
        return
    if owner is motion.OWNER:
        t=now()
        lease=t+.8
        if t>nod.until and not nod.offset and not nod.yaw_offset:
            release()
            return
        steer(None)
        return
    if owner is boot.OWNER:
        t=now()
        if state["mode"]!="face" or state.get("black") or state.get("flat"):
            release("Startup scan stopped • camera unavailable")
            return
        action=startup.advance(t,state["position"][1]-boot.HOME[1],box is not None,acquired>=LOCK_FRAMES)
        if action=="stop":
            release()
            return
        lease=t+.85
        if action!="track":
            worker.stdin.write(struct.pack("bb",steering.profile,40+action))
            state["position"][1]+=action
            return
        state.update(boot_scan=False,boot_follow=True)
    if not state["manual"]:
        if not worker:
            release("Follow needs a held pose")
            return
        if now()<settle_until:
            worker.stdin.write(bytes([128,0]))
            return
        if state["mode"] != "face":
            release("Follow requires Face mode")
            return
    if state["manual"]:
        state["searching"] = False
    if not worker:
        worker = start_motor(state["position"])
    if state["manual"]:
        step,pending = pending,0
        if now()-last_step > .25:
            step = 0
        if not step:
            # Manual packets encode pitch as signed odd magnitudes.
            pitch,yaw=state["position"]
            delta=max(-2,min(2,nod_target-nod.offset, max(0,boot.TRAVEL[0][1]-pitch)))
            if delta:
                step=(1 if delta>0 else -1)*(2*abs(delta)-1)
                nod.offset+=delta
            else:
                turn=max(-2,min(2,nod.yaw_target-nod.yaw_offset))
                lo,hi=boot.TRAVEL[1]
                turn=max(min(0,lo-yaw),min(max(0,hi-yaw),turn))
                step=2*turn
                nod.yaw_offset+=turn
        state["nodding"]=bool(nod.offset or nod.yaw_offset)
        if step:
            axis = (abs(step)-1)%2
            pos = state["position"]
            target = pos[axis]+((abs(step)+1)//2)*(1 if step>0 else -1)
        worker.stdin.write(struct.pack("bb",-128,step))
        state["remembered"]=True
        if step:
            pos[axis] = target
        return
    if state["mode"]=="face":
        required = 2 if now()-steering.seen<.55 else LOCK_FRAMES
        waiting = not box or (state["searching"] and acquired<required)
        state["searching"] = waiting
        if waiting:
            # Freeze immediately if a new candidate has appeared.
            if box:
                steering.remaining = [0,0]
                steering.previous = [0,0]
            steer(None)
            return
    x,y,w,h = box
    # A rotated preview reverses both image axes. The pan linkage moves
    # opposite to image X. Leave the manual command directions untouched.
    rotation = -1 if state["flip"] else 1
    pitch = round(100*((2*y+h)/H-1))*state["pitch"]*rotation
    yaw = -round(100*((2*x+w)/W-1))*state["yaw"]*rotation
    steer((pitch,yaw))


def steer(errors):
    position=state["position"]
    base=[position[0]-nod.offset,position[1]-nod.yaw_offset]
    packet,moves,blocked = steering.command(errors,base,now())
    offsets=[nod.offset,nod.yaw_offset]
    for i,target in enumerate((nod_target,nod.yaw_target)):
        if owner is not motion.OWNER and (not errors or abs(errors[i])>=(9,7)[i]):
            target=0
        lo,hi=steering.bounds[i]
        delta=max(-2,min(2,target-offsets[i]))
        combined=max(lo-position[i],-4,min(hi-position[i],4,moves[i]+delta))
        offsets[i]+=combined-moves[i]
        moves[i]=combined
    nod.offset,nod.yaw_offset=offsets
    state["nodding"]=bool(any(offsets) or owner is motion.OWNER)
    packet=struct.pack("bb",steering.profile,(moves[0]+4)*9+moves[1]+4)
    worker.stdin.write(packet)
    state.update(position=[p+d for p,d in zip(state["position"],moves)],
                 recovering=errors is None and any(moves),at_limit=blocked)


def camera_frames(cam):
    from dashboard_preview import tracking_frame
    while True:
        req=cam.capture_request()
        try:
            yield req,tracking_frame(req)
        finally:
            req.release()


def capture():
    from picamera2 import Picamera2
    import dashboard_preview
    global preview
    global latest, stamp, previous, acquired, last_seen, scanner
    cam = Picamera2()
    dashboard_preview.configure(cam)
    preview=dashboard_preview.Preview()
    cam.start()
    before = now()
    black_since = None
    for req,img in camera_frames(cam):
        black = not img[::6,::6].any()
        if black:
            if black_since is None:
                black_since = now()
                with lock:
                    release("Black camera signal. Motors stopped.")
            if now()-black_since>3:
                raise RuntimeError("Persistent zero frames. Restarting camera.")
        else:
            black_since = None
        with lock:
            if state["flip"]:
                img = cv.flip(img,-1)
            gray = cv.resize(cv.cvtColor(img,cv.COLOR_BGR2GRAY),(W//2,H//2))
            box = None
            if state["mode"] == "face" and not black:
                box = face(img, previous if now()-last_seen < .35 else None)
                if box:
                    previous = box
            if state["mode"] in ("face","object") and not black:
                if scanner is None:
                    scanner = Scanner()
                seq,objects = scanner.scan(img,state["seq"]+1,interval=.85 if state["mode"]=="face" else .3)
                state.update(detected_seq=seq,objects=objects,detector_error=scanner.error)
            if black:
                state.update(detected_seq=None,objects=[])
                if state["armed"]:
                    release("Black camera signal. Motors stopped.")
            state["black"]=black
            detail = gray[:264].reshape(6,44,8,60).std(axis=(1,3)).max()
            state["flat"]=bool(detail<6)
            acquired = (acquired+1 if now()-last_seen<.35 else 1) if box and not state["flat"] else 0
            if box:
                last_seen = now()
            try:
                if boot.consume_request(now()):
                    begin_boot_scan(now())
                auto_follow(now(),box)
                speech_tick(now())
                follow(box)
            except OSError:
                release("Servo controller unavailable")
            stamp = now()
            state.update(seq=state["seq"]+1, box=box,
                         fps=round(.85*state["fps"]+.15/max(.001,stamp-before),1))
            before = stamp
            latest = cv.imencode(".jpg",img,[cv.IMWRITE_JPEG_QUALITY,82])[1].tobytes()
            if state["mode"]=="astra":
                snapshots.append((state["seq"],latest))
            else:
                preview.offer(req,state)


@app.before_request
def guard():
    if request.host not in ("127.0.0.1:8765","localhost:8765"):
        abort(403)
    if request.method == "POST" and (request.headers.get("Origin") != "http://"+request.host
                                     or not request.is_json):
        abort(403)


@app.after_request
def private(resp):
    resp.headers.update({"Cache-Control":"no-store","X-Frame-Options":"DENY",
                         "Cross-Origin-Resource-Policy":"same-origin"})
    return resp


@app.get("/")
def index():
    return send_file("index.html")


@app.route("/voice", methods=["GET","POST"])
def voice_control():
    command="status"
    if request.method=="POST":
        data=request.get_json()
        if not isinstance(data,dict) or data.get("action") not in ("enable","mute","sleep"):
            abort(400)
        command=data["action"]
    try:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(.8)
            sock.connect(str(Path(__file__).resolve().parent/"voice"/"control.sock"))
            sock.sendall(command.encode()+b"\n")
            with sock.makefile("rb") as stream:
                return json.loads(stream.readline(16384))
    except (OSError,ValueError):
        return {"state":"Voice offline"},503


@app.get("/frame")
def frame():
    global lease
    with lock:
        if not latest or now()-stamp > 1:
            abort(503)
        if owner and owner == request.headers.get("X-Viewer"):
            lease = now()+.85
        data=latest
        meta=dict(state,ready=acquired>=LOCK_FRAMES)
        if preview and request.args.get("full")=="1" and state["mode"]!="astra":
            preview.wanted_until=now()+1.5
            item=preview.latest
            if (item and now()-item[2]<.8 and item[1]["mode"]==state["mode"]
                    and item[1]["flip"]==state["flip"]):
                data,shown,_=item
                if request.args.get("after")==str(shown["seq"]):
                    return Response(status=204)
                for key in ("box","objects","detected_seq"):
                    meta[key]=shown[key]
                meta["preview_seq"]=shown["seq"]
        return Response(data,mimetype="image/jpeg",headers={"X-State":json.dumps(meta)})


@app.get("/astra/status")
def astra_status():
    return {"configured":bool(astra.credential()),"model":astra.MODEL}


@app.post("/astra/analyze")
def analyze():
    data = request.get_json()
    if not isinstance(data,dict) or type(data.get("seq"))!=int:
        abort(400)
    question=data.get("question","")
    if not isinstance(question,str) or len(question)>350:
        abort(400)
    with lock:
        if state["mode"]!="astra" or now()-stamp>1:
            return {"error":"Open Astra and wait for live video."},409
        jpeg=next((frame for seq,frame in reversed(snapshots) if seq==data["seq"]),None)
    if not jpeg:
        return {"error":"That frame expired. Please analyze a new frame."},409
    # Keep the network request out of the camera and motor critical section.
    return astra.analyze(jpeg,question.strip())


@app.post("/control")
def control():
    global steering,settle_until
    global owner,lease,previous,acquired,pending,last_step
    data = request.get_json()
    if not isinstance(data,dict):
        abort(400)
    action = data.get("action")
    with lock:
        if action=="select":
            return "Detection is automatic",400
        if action=="detach":
            if isinstance(owner,str) and owner==data.get("viewer"):
                release()
            return "ok"
        if action=="auto_face":
            enabled=data.get("enabled")
            if type(enabled) is not bool:
                abort(400)
            if enabled and (state["mode"]!="face" or isinstance(owner,str)):
                return "Stop manual control and select Face first",409
            if not enabled and owner is boot.OWNER:
                release()
            state.update(auto_follow=enabled,message="")
            acquired=0
            return "ok"
        if action=="nods":
            if type(data.get("enabled")) is not bool:
                abort(400)
            state["nods"]=data["enabled"]
            if not state["nods"] and owner is motion.OWNER:
                release()
            return "ok"
        if action=="arm" and state["mode"]!="face":
            return "Only Face mode supports follow",409
        if action=="start_pose":
            pose=data.get("position")
            if pose not in (list(boot.HOME),[-141,-19],[0,0]) or not all(type(x)==int for x in pose):
                abort(400)
            if (owner or worker or state["remembered"] or state["mode"]!="face"
                    or state.get("black") or not data.get("viewer") or now()-stamp>.35
                    or data.get("seq") not in range(state["seq"]-6,state["seq"]+1)):
                return "Wait for live Face mode and recheck the starting position",409
            owner,lease=data["viewer"],now()+.85
            state.update(position=pose,manual=True,armed=True,auto_follow=False,message="")
            return "ok"
        if action=="hold":
            if (owner or worker or not data.get("viewer") or now()-stamp>.35
                    or data.get("position")!=state["position"] or not state["remembered"]):
                return "Check the displayed pose and try again",409
            owner,lease=data["viewer"],now()+.85
            state.update(manual=True,armed=True,auto_follow=False,message="")
            return "ok"
        if action=="pause":
            if not owner or owner!=data.get("viewer") or not worker:
                return "No active controller",409
            steering=None
            nod.stop()
            state.update(manual=True,recovering=False,searching=False,at_limit="",message="")
            return "ok"
        if action=="step":
            viewer = data.get("viewer")
            axis,sign = data.get("axis"),data.get("sign")
            if (not isinstance(viewer,str) or not viewer or axis not in ("pitch","yaw")
                    or type(sign)!=int or sign not in (-1,1)):
                abort(400)
            if now()-stamp>.35 or data.get("seq",0) not in range(state["seq"]-6,state["seq"]+1):
                return "Wait for fresh video",409
            if owner and (owner!=viewer or not state["manual"]):
                return "Stop motors before manual control",409
            if nod.offset or nod.yaw_offset:
                last_step=now()
                return "Returning from nod. Tap again in a moment.",409
            if not owner and not data.get("first"):
                return "Press again to start",409
            i = 0 if axis=="pitch" else 1
            pos = state["position"]
            size = data.get("size",1)
            if type(size)!=int or size not in state["step_sizes"]:
                abort(400)
            direction = sign*state[axis]
            target = pos[i]+direction*size
            if not 0 < 1500+5*target < 20000:
                return "Invalid pulse for a 50 Hz PWM signal",409
            outside = max(abs(target),abs(pos[i]))>10
            if outside and data.get("first") is not True:
                return "Tap once per step beyond ±10",409
            if pending or now()-last_step<(.3 if outside and abs(target)>abs(pos[i]) else .12):
                return "idle",200
            count = abs(target-pos[i])
            pending = direction*(2*(count-1)+i+1)
            last_step = now()
            owner,lease = viewer,last_step+.85
            state.update(manual=True,armed=True,auto_follow=False,message="")
            return "ok"
        if action == "arm":
            if nod.offset or nod.yaw_offset:
                last_step=now()
                return "Wait for the nod to finish",409
            if not state["manual"] or not worker or worker.poll() is not None or now()>lease:
                return "Hold a pose before starting Follow",409
            if (pending or acquired<LOCK_FRAMES or now()-stamp>.35 or not data.get("viewer")
                    or (owner and (not state["manual"] or owner!=data["viewer"]))):
                return "Wait for a steady target",409
            span = [data.get("pitchRange",10),data.get("yawRange",10)]
            if any(type(v)!=int or v not in RANGES[i] for i,v in enumerate(span)):
                abort(400)
            if any(1500+5*(p-r)<=0 or 1500+5*(p+r)>=20000
                   for p,r in zip(state["position"],span)):
                return "Choose a smaller range or adjust the starting position",409
            steering = Steering(state["position"],span,data.get("recovery") is True)
            state.update(span=span)
            settle_until=now()+.25
            owner = data["viewer"]
            lease = now()+.85
            pending = 0
            state.update(armed=True,manual=False,message="")
            return "ok"
        if not state["manual"] or action not in ("face","view","object","astra"):
            release()
        if action == "stop":
            state.update(auto_follow=False,nods=False)
            return "ok"
        if action in ("pitch","yaw"):
            state[action] *= -1
            return "ok"
        if action in ("face","object","view","astra","rotate"):
            snapshots.clear()
            if action=="rotate":
                state["flip"] = not state["flip"]
            else:
                state["mode"] = action
            previous = None
            state.update(objects=[],detected_seq=None,detector_error=False)
            if scanner is not None:
                scanner.reset()
        else:
            abort(400)
        state["box"] = None
        acquired = 0
        return "ok"


if __name__=="__main__":
    load_pose()
    pause_once=pose_file.with_name("kino-pause-once")
    if pause_once.exists():
        state.update(auto_follow=False,nods=False)
        pause_once.unlink()
    nod.listen()
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    def serve_camera():
        try:
            capture()
        finally:
            with lock:
                release()
            os._exit(1)
    threading.Thread(target=serve_camera,daemon=True).start()
    app.run(host="127.0.0.1",port=8765,threaded=True,use_reloader=False)
