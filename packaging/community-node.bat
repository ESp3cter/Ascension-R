@echo off
rem A community node of the multiplayer, for a PC that others on the internet reach (docs/COMMUNITY_NODE.md in the
rem port's repository): it introduces players to each other and carries for the ones that cannot reach each other. It
rem needs no game and runs until this window is closed. "community-node --help" lists its options.
setlocal
title Ascension-R community node
"%~dp0kit\python\python.exe" "%~dp0kit\scripts\mp_p2p.py" community %*
if errorlevel 1 pause
exit /b %ERRORLEVEL%
