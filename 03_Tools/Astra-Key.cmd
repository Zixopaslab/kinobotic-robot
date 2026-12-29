@echo off
if not defined KINO_HOST set "KINO_HOST=kino@kino.local"
title Kino - Private OpenAI API key setup
echo This saves your key only on the Pi, under your kino account.
ssh -tt -o BatchMode=yes -o StrictHostKeyChecking=yes %KINO_HOST% "python3 ~/kino-view/setup_key.py"
pause
