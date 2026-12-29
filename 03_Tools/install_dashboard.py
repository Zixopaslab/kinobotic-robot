"""Run from ~/kino-view/voice/dashboard after testing the staged build."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request

stage=Path(__file__).resolve().parent
root=stage.parent.parent
assert stage.name=="dashboard" and root.name=="kino-view"
old={"app.py":"372dd6b495a57828eff519117f6a09e04bedc1e695e448aa09e93a4b6432b54f",
     "index.html":"ae29cf67ee5f9d9d81e6e92b82414b2b32b6f50ed264d8aa0d41cca45ae6b464"}

def idle():
    with urllib.request.urlopen("http://127.0.0.1:8765/frame",timeout=2) as r:
        return json.loads(r.headers["X-State"])["armed"] is False

def check():
    for f,digest in old.items():
        if hashlib.sha256((root/f).read_bytes()).hexdigest()!=digest:
            raise SystemExit("Dashboard changed. Stopping to avoid overwrite.")

check()
backup=stage/"previous"
backup.mkdir(exist_ok=True)
for f in old:
    shutil.copy2(root/f,backup/f)
while True:
    if idle():
        time.sleep(1)
        check()
        if idle():
            break
    time.sleep(1)
for f in old:
    os.replace(stage/f,root/f)
subprocess.run(["systemctl","--user","restart","kino-view"],check=True)
