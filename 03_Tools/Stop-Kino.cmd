@echo off
if not defined KINO_HOST set "KINO_HOST=kino@kino.local"
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes %KINO_HOST% "systemctl --user stop kino-view.service"
if errorlevel 1 pause
