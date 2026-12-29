"""No output to live sockets, audio or motors."""
from unittest.mock import patch
import app as a
import startup_scan as b

with patch.object(a.subprocess,"Popen") as motor,patch.object(a,"now") as clock:
    motor.return_value.poll.return_value=None
    motor.return_value.wait.return_value=0
    a.state.update(position=list(b.HOME),remembered=True,black=False)
    def frame(i, token=1, rms=.13):
        t=10+i*.075
        clock.return_value=t
        a.nod.queue.append((token,t,rms))
        a.speech_tick(t)
        a.follow(None)
        return a.state["position"][0]
    values=[frame(i) for i in range(25)]
    assert min(values)==-153 and max(values)==-145
    assert all(abs(x-y)<=2 for x,y in zip(values,values[1:]))
    for i in range(25,34):frame(i,rms=-1)
    assert a.state["position"]==list(b.HOME) and not a.state["armed"]
    for i in range(35,40):frame(i,2)
    assert a.state["nodding"]
    a.release()
    for i in range(40,64):frame(i,2)
    assert not a.state["armed"]
    a.state.update(position=[-239,90])
    for i in range(64,84):frame(i,3)
    assert not a.state["armed"]
    print("PASS: speech pitch delta 0..40 us, return, stop override, outside home range ignored")
    a.state.update(position=list(b.HOME),manual=True,armed=True)
    a.owner='viewer'
    a.lease=30
    a.last_step=0
    manual=[frame(i,4) for i in range(85,110)]
    assert max(manual)==-145
    for i in range(110,120):frame(i,4,-1)
    assert a.state["position"]==list(b.HOME) and a.state["armed"] and a.state["manual"]
    a.last_step=19
    assert all(frame(i,5)==-153 for i in range(120,132))
    a.lease=0
    frame(132,5)
    assert not a.state["armed"]
    print("PASS: manual hold nod, restore, no motion during adjustment, lease timeout")
    for token,rms,peak in [(6,.06,7),(7,.13,8)]:
        positions=[]
        for i in range(15):
            t=token*10+i/7.6
            clock.return_value=t
            a.nod.queue.append((token,t,rms if i<7 else -1))
            a.speech_tick(t)
            a.follow(None)
            positions.append(a.state["position"][0]-b.HOME[0])
        assert max(positions)==peak and positions[-1]==0 and not a.state["armed"]
    print("PASS: 35 and 40 us nods at 7.6 fps, both return home")
