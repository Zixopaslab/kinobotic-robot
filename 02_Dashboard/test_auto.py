"""Simulated gestures, automatic acquisition, and dashboard overrides."""
from unittest.mock import patch
import app as a
import startup_scan as b

with patch.object(a.subprocess,"Popen") as motor,patch.object(a,"now") as clock:
    motor.return_value.poll.return_value=None
    motor.return_value.wait.return_value=0
    a.state.update(position=list(b.HOME),remembered=True,black=False,flat=False)
    t=10.
    def tick(box=None,rms=None):
        global t
        t+=.125
        clock.return_value=t
        a.stamp=t
        if rms is not None:
            a.nod.queue.append((1,t,rms))
        a.acquired=a.acquired+1 if box else 0
        a.auto_follow(t,box)
        a.speech_tick(t)
        a.follow(box)
        return a.state["position"][1]
    turns=[tick(rms=.12) for _ in range(60)]
    assert -6<=min(turns)<=-4 and 4<=max(turns)<=6
    for _ in range(8):tick(rms=-1)
    assert a.state["position"]==list(b.HOME) and not a.owner
    right=(680,190,160,160)
    for _ in range(3):tick(right)
    assert not a.owner
    for _ in range(80):tick(right)
    assert a.owner is b.OWNER and a.state["position"][1]==-163
    for _ in range(44):tick()
    assert not a.owner and a.state["auto_follow"]
    for _ in range(12):tick(right)
    assert a.state["position"][1]==-163 and a.state["boot_follow"]
    client=a.app.test_client()
    url="http://127.0.0.1:8765"
    def post(action,**kwargs):
        assert client.post("/control",base_url=url,headers={"Origin":url},
            json=dict(action=action,viewer="web",**kwargs)).status_code==200
    post("detach")
    assert a.owner is b.OWNER
    post("stop")
    for _ in range(12):tick(right)
    assert not a.owner
    post("auto_face",enabled=True)
    for _ in range(4):tick(right)
    assert a.owner is b.OWNER
    post("auto_face",enabled=False)
    post("hold",position=a.state["position"])
    for _ in range(5):tick(right)
    assert a.owner=="web" and a.state["manual"]
    post("detach")
    assert not a.owner
    print("PASS: alternating turns, return, stable face, loss, reacquisition, travel, detach, Stop and hold")
