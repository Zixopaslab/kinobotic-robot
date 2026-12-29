import subprocess,struct
import app as a
import startup_scan as boot

assert boot.TRAVEL==((-200,-18),(-163,107))
for axis in range(2):
    for direction in (-1,1):
        p=list(boot.HOME)
        end=boot.TRAVEL[axis][direction>0]
        steering=a.calibrated(p)
        errors=[0,0]
        errors[axis]=direction*90
        for t in range(150):
            _,moves,_=steering.command(errors,p,t)
            p=[x+d for x,d in zip(p,moves)]
            assert boot.inside(p)
        assert p[axis]==end
        for step in (0,direction,-direction):
            cmd=['./head','--simulate','--pose',*map(str,p)]
            with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
                proc.stdin.write(struct.pack('bb',-114,40+step*(9 if axis==0 else 1)))
                proc.stdin.flush()
                rc=proc.wait(timeout=3)
                assert rc==(1 if step==direction else 0),(cmd,step,rc)
                if not rc:
                    assert int(proc.stdout.read().split()[axis])==1500+5*(end+step)
print("PASS: Python and C++ at all four boundaries, inward, hold and rejection")
