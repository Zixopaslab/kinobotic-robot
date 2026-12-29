"""Run on the Pi with env/bin/python test_tracking.py. No motor access."""
import subprocess
import time
from unittest.mock import patch
import app
from objects import confirmed

sample=dict(box=[30,40,100,70],label="cup",score=.48)
assert not confirmed([sample],[])
assert not confirmed([sample],[[dict(sample,label="bottle")]])
assert confirmed([sample],[[dict(sample,box=[45,45,100,70])]])==[sample]
assert confirmed([dict(sample,score=.8)],[])

client = app.app.test_client()
url = "http://127.0.0.1:8765"
def command(action,**kwargs):
    return client.post("/control",base_url=url,headers={"Origin":url},
                       json={"action":action,**kwargs}).status_code
assert client.post("/control",base_url=url,json={"action":"arm"}).status_code == 403
assert command("arm",viewer="test")==409
assert command("object")==200
assert command("select",seq=5,rect=[200,162,76,84])==400
with patch.object(app.subprocess,"Popen") as inactive:
    app.state["objects"]=[sample]
    app.acquired=6
    app.stamp=app.now()
    assert command("arm",viewer="test")==409
    app.follow(None)
    inactive.assert_not_called()
    assert command("face")==200
    assert app.state["objects"]==[]
print("PASS: detection mode rejects selection and follow, no motor process")
app.acquired = 5
app.stamp = app.now()
def hold_pose():
    app.state["remembered"]=True
    app.stamp=app.now()
    assert command("hold",viewer="test",position=app.state["position"])==200
    app.follow(None)

with patch.object(app.subprocess,"Popen") as fake:
    assert command("arm",viewer="test")==409
    fake.assert_not_called()
    fake.return_value.poll.return_value=None
    hold_pose()
    assert command("arm",viewer="test")==200
    app.follow((100,100,76,84))
    fake.return_value.stdin.write.assert_called_with(bytes([128,0]))
    app.settle_until=0
    fake.return_value.poll.return_value=None
    fake.return_value.wait.return_value=0
    app.last_seen=app.now()
    app.follow(None)
    assert app.state["armed"] and app.state["searching"]
    fake.return_value.stdin.write.assert_called_with(bytes([130,40]))
    app.follow((400,190,160,160))
    assert not app.state["searching"]
    app.last_seen=app.now()-2
    app.follow(None)
    assert app.state["searching"]
    assert command("stop")==200
    hold_pose()
    assert command("arm",viewer="test")==200
    app.lease=0
    app.follow((100,100,76,84))
    assert not app.state["armed"]
    app.stamp=app.now()
    move=dict(viewer="test",seq=app.state["seq"],axis="yaw",sign=1,first=True)
    assert command("step",**move)==200
    app.follow(None)
    assert app.state["position"]==[0,1]
    app.follow(None)
    assert app.state["position"]==[0,1]
    fake.return_value.stdin.write.assert_called_with(bytes([128,0]))
    assert command("step",**dict(move,viewer="other"))==409
    assert command("face")==200 and app.state["manual"]
    assert command("stop")==200 and not app.state["armed"]
    assert command("step",**dict(move,first=False))==409
    app.last_step=0
    assert command("step",**dict(move,axis="pitch"))==200
    app.follow(None)
    assert app.state["position"]==[app.state["pitch"],1]
    app.lease=0
    app.follow(None)
    assert not app.state["armed"]
manual=subprocess.Popen(["./head","--simulate"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
commands=[2,0,1,-2,-1]+[1]*13+[-2]*13+[0]
for cmd in commands:
    manual.stdin.write(bytes([128,cmd%256]))
    manual.stdin.flush()
    time.sleep(.015)
assert manual.wait(timeout=1)==0
poses=manual.stdout.read().splitlines()
assert poses[:5]==[b"1500 1505",b"1500 1505",b"1505 1505",b"1505 1500",b"1500 1500"]
assert poses[-1]==b"1565 1435"
print("PASS: manual steps both axes, hold, limits, owner, stop and timeout")
with patch.object(app.subprocess,"Popen") as fake:
    fake.return_value.poll.return_value=None
    fake.return_value.wait.return_value=0
    app.stamp=app.now()
    app.last_step=0
    app.state["position"]=[10,10]
    cal=dict(move,calibrate=True)
    assert command("step",**dict(cal,first=False))==409
    assert command("step",**move)==200
    app.follow(None)
    fake.return_value.stdin.write.assert_called_with(bytes([128,2]))
    assert app.state["position"]==[10,11]
    app.last_step=0
    assert command("step",**dict(cal,axis="pitch",sign=app.state["pitch"]))==200
    app.follow(None)
    assert app.state["position"]==[11,11]
    app.last_step=0
    assert command("step",**dict(cal,sign=-1))==200
    app.follow(None)
    assert app.state["position"]==[11,10]
    app.acquired=5
    app.stamp=app.now()
    assert command("arm",viewer="test")==200
    app.settle_until=0
    app.follow((400,190,160,160))
    fake.return_value.stdin.write.assert_called_with(bytes([130,40]))
    assert command("stop")==200
for axis in (1,2):
    for sign in (1,-1):
        p=subprocess.Popen(["./head","--simulate"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        for i in range(104):
            p.stdin.write(bytes([128,(axis*sign)%256]))
            p.stdin.flush()
            time.sleep(.003)
        assert p.wait(timeout=1)==0
        data=[list(map(int,line.split())) for line in p.stdout.readlines()]
        assert data[10][axis-1]==1500+sign*55
        assert data[-1][axis-1]==1500+sign*520
        assert all(row[2-axis]==1500 for row in data)
p=subprocess.Popen(["./head","--simulate"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
for step in [2]*10+[-1]*12+[2]*3+[1]:
    p.stdin.write(bytes([129,step%256]))
    p.stdin.flush()
    time.sleep(.01)
assert p.wait(timeout=1)==0
poses=p.stdout.read().splitlines()
assert poses[21]==b"1440 1550" and poses[-1]==b"1445 1565"
print("PASS: both directions on both axes beyond 100, repeat rejection and return")
with patch.object(app.subprocess,"Popen") as fake:
    fake.return_value.poll.return_value=None
    fake.return_value.wait.return_value=0
    app.stamp=app.now()
    app.state["position"]=[0,0]
    for invalid in (0,True,3,11,-1,"10"):
        assert command("step",**move,size=invalid)==400
    packets=[]
    for axis in ("pitch","yaw"):
        for size in (1,2,5,10):
            app.last_step=0
            assert command("step",**dict(move,axis=axis),size=size)==200
            app.follow(None)
            packets.append(fake.return_value.stdin.write.call_args.args[0])
    assert app.state["position"]==[-18,18]
    app.state["position"][1]=97
    app.last_step=0
    assert command("step",**move,size=10)==200
    app.follow(None)
    assert app.state["position"]==[-18,107]
    fake.return_value.stdin.write.assert_called_with(bytes([128,20]))
    app.last_step=0
    app.state["position"]=[-100,107]
    assert command("step",**dict(move,axis="pitch"))==200
    app.follow(None)
    assert app.state["position"]==[-101,107]
    fake.return_value.stdin.write.assert_called_with(bytes([128,255]))
    app.state["position"]=[0,3699]
    assert command("step",**move,size=10)==409
    app.state["position"]=[0,-299]
    assert command("step",**dict(move,sign=-1))==409
    assert command("stop")==200
p=subprocess.Popen(["./head","--simulate"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
for packet in packets:
    p.stdin.write(packet)
    p.stdin.flush()
    time.sleep(.02)
assert p.wait(timeout=1)==0
poses=p.stdout.read().splitlines()
assert poses==[b"1495 1500",b"1485 1500",b"1460 1500",b"1410 1500",
              b"1410 1505",b"1410 1515",b"1410 1540",b"1410 1590"]
print("PASS: all four sizes, pitch -101, yaw +107, invalid waveform rejection")
proc = subprocess.Popen(["./head","--simulate"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
for _ in range(14):
    proc.stdin.write(bytes([100,156]))
    proc.stdin.flush()
    time.sleep(.105)
assert proc.wait(timeout=1)==0
assert proc.stdout.read().splitlines()[-1]==b"1550 1450"
print("PASS: face loss, origin guard, arm, target loss, lease, limits and watchdog")
proc=subprocess.Popen(["./head","--simulate"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
for cmd in [bytes([128,237])]*12+[bytes([128,236])]*9:
    proc.stdin.write(cmd)
    proc.stdin.flush()
    time.sleep(.008)
for cmd in [bytes([0,0])]+[bytes([100,156])]*12+[bytes([0,0])]:
    proc.stdin.write(cmd)
    proc.stdin.flush()
    time.sleep(.106)
assert proc.wait(timeout=1)==0
poses=proc.stdout.read().splitlines()
assert poses[20]==poses[21]==b"900 1050"
assert poses[-1]==poses[-2]==b"950 1000"
print("PASS: follow from pitch -120 yaw -90, no center jump, relative range and hold")
assert command("face")==200
app.acquired=app.LOCK_FRAMES
app.stamp=app.now()
left=(140,220,100,100)
right=(720,220,100,100)
with patch.object(app.subprocess,"Popen") as fake:
    motor=fake.return_value
    motor.poll.return_value=None
    motor.wait.return_value=0
    app.state["position"]=[-40,0]
    hold_pose()
    assert fake.call_args.args[0]==["./head","--pose","-40","0"]
    assert command("arm",viewer="test")==200
    app.settle_until=0
    app.follow(left)
    left_command=motor.stdin.write.call_args.args[0]
    assert left_command==bytes([130,43])
    app.steering.seen-=60
    app.last_seen=app.now()-60
    app.acquired=0
    app.follow(None)
    assert app.state["armed"] and app.state["searching"]
    motor.stdin.write.assert_called_with(bytes([130,40]))
    for n in range(1,app.LOCK_FRAMES):
        app.acquired=n
        app.follow(right)
        motor.stdin.write.assert_called_with(bytes([130,40]))
    app.acquired=app.LOCK_FRAMES
    app.steering.last_move-=1
    app.follow(right)
    assert not app.state["searching"] and app.state["armed"]
    motor.stdin.write.assert_called_with(bytes([130,37]))
    app.state["flip"]=True
    app.steering.last_move-=1
    app.follow(right)
    motor.stdin.write.assert_called_with(left_command)
    app.state["flip"]=False
    app.follow(None)
    app.lease=0
    app.follow(None)
    assert not app.state["armed"] and not app.state["searching"]
    app.follow(left)
    assert not app.state["armed"]
    app.stamp=app.now()
    hold_pose()
    assert command("arm",viewer="test")==200
    app.follow(None)
    assert command("pause",viewer="test")==200
    assert app.state["manual"]
    assert command("stop")==200
    app.follow(right)
    assert not app.state["armed"]
print("PASS: opposite yaw, rotated preview, 60s absence, reacquire, disconnect and stop")
proc=subprocess.Popen(["./head","--simulate","--pose","-40","0"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
for pkt in [bytes([128,0]),bytes([130,40]),bytes([130,49])]:
    proc.stdin.write(pkt)
    proc.stdin.flush()
    time.sleep(.02)
assert proc.wait(timeout=1)==0
assert proc.stdout.read().splitlines()==[b"1300 1500",b"1300 1500",b"1305 1500"]
print("PASS: no center jump on start, hold, pause and resume")
for direction in (-1,1):
    for enabled in (True,False):
        pos=[0,0]
        driver=app.Steering(pos,[20,30],enabled)
        packets=[]
        expected=[]
        for n,errors in enumerate([(50*direction,72*direction)]*2+[None]*9+[(0,0)]+[(0,70*direction)]*9):
            packet,delta,blocked=driver.command(errors,pos,n*.07)
            pos=[a+b for a,b in zip(pos,delta)]
            packets.append(packet)
            expected.append([1500+p*5 for p in pos])
            if n==1: assert pos==[4*direction,8*direction]
            if n==10: assert pos==([8*direction,18*direction] if enabled else [4*direction,8*direction])
        assert blocked=="yaw" and pos[1]==30*direction
        p=subprocess.Popen(["./head","--simulate"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        for pkt in packets:
            p.stdin.write(pkt)
            p.stdin.flush()
            time.sleep(.01)
        assert p.wait(timeout=1)==0
        assert [list(map(int,r.split())) for r in p.stdout.readlines()]==expected
driver=app.Steering([0,0],[10,30],True)
for n,errors in enumerate([(0,0),(0,0),None,None]):
    assert driver.command(errors,[0,0],n*.07)[1]==[0,0]
print("PASS: adaptive motion, edge recovery on/off, center loss, range feedback and exact C++ output")
