@echo off
if not defined KINO_HOST set "KINO_HOST=kino@kino.local"
setlocal

set "HOSTPI=%KINO_HOST%"
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes %HOSTPI% "systemctl --user start kino-view.service"
if errorlevel 1 goto failed
curl.exe -fsS --max-time 3 http://127.0.0.1:8765/ -o NUL 2>NUL
if errorlevel 1 start "" /min ssh -N -T -o StrictHostKeyChecking=yes -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -L 127.0.0.1:8765:127.0.0.1:8765 %HOSTPI%
curl.exe -fsS --retry 5 --retry-connrefused --retry-delay 1 http://127.0.0.1:8765/frame -o NUL
if errorlevel 1 goto failed
start "" "http://127.0.0.1:8765/"
exit /b 0
:failed
echo Check Pi power, camera and SSH connectivity.
pause
exit /b 1
