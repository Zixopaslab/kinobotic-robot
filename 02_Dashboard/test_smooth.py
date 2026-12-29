"""Test the real pacing loop with hardware writes disabled."""
import subprocess as sp
import time,struct

def start():
    return sp.Popen(['./head','--trace','--pose','-153','0'],stdin=sp.PIPE,stdout=sp.PIPE)

def packet(p,profile,value):
    p.stdin.write(struct.pack('bb',profile,value))
    p.stdin.flush()

def read(p):
    return tuple(map(int,p.stdout.readline().split()))

p=start()
packet(p,-128,20)
assert read(p)==(735,1505)
t=time.monotonic()
for i in range(2,11):
    assert read(p)==(735,1500+i*5)
assert time.monotonic()-t>.15
packet(p,-128,0)
packet(p,-114,40+9*2-4)
for i in range(1,5):
    assert read(p)==(735+min(i,2)*5,1550-i*5)
packet(p,-128,0)
assert p.wait(timeout=1)==0 and not p.stdout.read()
print('PASS: manual 10-step ramp, dual axis, silent hold, watchdog')
p=start()
packet(p,-128,20)
assert read(p)==(735,1505)
packet(p,-128,-20)
assert read(p)==(735,1500)
packet(p,-128,19)
assert read(p)==(740,1500)
p.stdin.close()
assert p.wait(timeout=.4)==0 and not p.stdout.read()
print('PASS: reversal replaces unfinished target, disconnect interrupts ramp')
