@echo off
rem The mod tools (MODDING.md in the port's repository) with the Kit's own Python, for example:
rem   modtools extract textures-all
rem   modtools hd
rem hd and upscale need Pillow and NumPy: modtools hd --check --get-tools downloads them for the Kit's Python. Or set
rem MODTOOLS_PYTHON to a python.exe of your own that has them (python -m pip install pillow numpy), and this uses it.
setlocal
set "PY=%MODTOOLS_PYTHON%"
if not defined PY set "PY=%~dp0kit\python\python.exe"
"%PY%" "%~dp0kit\scripts\modtools.py" %*
exit /b %ERRORLEVEL%
