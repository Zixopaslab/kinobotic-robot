"""Run on the Pi. No hardware control or microphone input."""
import asyncio
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import app
import startup_scan as scan
from voice import kino_startup as intro

async def startup():
    voice=SimpleNamespace()
    clips=[]
    async def play(pcm):
        clips.append((voice.state,pcm))
    async def hardware():
        clips.append("scan")
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/"intro.pcm").write_bytes(b"hello")
        (root/"heartbeat.pcm").write_bytes(bytes(144000))
        with patch.object(intro,"ROOT",root),patch.object(intro,"MARKER",root/"boot"),patch.object(intro,"start_hardware",hardware):
            await intro.introduction(voice,play)
            await intro.introduction(voice,play)
            assert clips==["scan",("Introducing Kino",b"hello"),("Heartbeat",bytes(144000))]
            assert voice.caption==""
    print("PASS: scan before greeting, 3s beat, no replay on service restart")
asyncio.run(startup())

with patch.object(app.subprocess,'Popen') as fake, patch.object(app,'now') as clock:
    p=fake.return_value
    p.poll.return_value=None
    p.wait.return_value=0
    app.state.update(flat=False,armed=False,black=False,remembered=False)
    def start():
        app.state.update(remembered=False)
        clock.return_value=10
        app.begin_boot_scan(10)
        assert app.owner is scan.OWNER
        assert fake.call_args.args[0]==["./head","--pose","-153","0"]
        assert app.steering.origin==[-153,0]
    start()
    poses=[]
    for i in range(160):
        clock.return_value=10+i/16
        app.follow(None)
        poses.append(app.state["position"][1])
        assert 1500+5*app.state["position"][0]==735
        if not app.state["armed"]:break
    assert max(poses)==22 and min(poses)==-22 and poses[-1]==0 and not app.state["armed"]
    start()
    for i in range(15):
        clock.return_value=10+i*.08
        app.follow(None)
    yaw=app.state["position"][1]
    for i in range(1,5):
        app.acquired=i
        clock.return_value+=.08
        app.follow((400,190,160,160))
        assert app.state["boot_follow"]==(i==4)
        assert app.state["position"][1]==yaw
    clock.return_value+=.08
    app.follow((650,190,160,160))
    assert app.state["position"][1]<yaw
    for i in range(70):
        clock.return_value+=.08
        app.follow(None)
    assert not app.state["armed"] and app.owner is None
    start()
    app.release()
    app.follow(None)
    assert not app.state["armed"]
    start()
    clock.return_value+=1
    app.follow(None)
    assert not app.state["armed"]
    app.state.update(remembered=False,flat=True)
    app.begin_boot_scan(clock.return_value)
    assert app.worker is None
    print("PASS: 735/1500 startup, sweep, stop on detection, steady face lock, follow, face loss, manual stop, timeout, blank feed")
