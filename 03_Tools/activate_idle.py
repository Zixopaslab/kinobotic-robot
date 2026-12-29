"""Run from manual-stage to install Astra when the camera controller is idle."""
import shutil
import subprocess
import time
import json
import urllib.request
import os
from pathlib import Path

def pid():
    return subprocess.check_output(["systemctl","--user","show","kino-view",
                                    "-p","MainPID","--value"]).strip()

def idle():
    with urllib.request.urlopen("http://127.0.0.1:8765/frame", timeout=2) as response:
        s=json.loads(response.headers["X-State"])
        if s.get("astra_available"):
            raise SystemExit(0)
        return not s["armed"]

stage=Path(__file__).resolve().parent
assert stage.name=="manual-stage"
root=stage.parent
original=pid()
while original!=b"0" and pid()==original:
    if idle():
        time.sleep(.7)
        if idle() and pid()==original:
            backup=root/"before-astra"
            backup.mkdir(exist_ok=True)
            for name in ("astra.py","test_astra.py","app.py","index.html"):
                if (root/name).exists() and not (backup/name).exists():
                    shutil.copy2(root/name,backup/name)
                shutil.copy2(stage/name,root/(name+".next"))
            if not idle() or pid()!=original:
                continue
            for name in ("astra.py","test_astra.py","app.py","index.html"):
                os.replace(root/(name+".next"),root/name)
            subprocess.run(["systemctl","--user","restart","kino-view"],check=True)
            break
    time.sleep(.5)
