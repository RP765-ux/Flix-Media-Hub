@echo off
setlocal
cd /d "%~dp0"
set "PYTHONHOME="
set "PYTHONPATH="
python.exe -B -c "import aiohttp, psutil, tkinter" >nul 2>&1
if errorlevel 1 (
  "%SystemRoot%\py.exe" -3 -B android_pc\server.py --stop
) else (
  python.exe -B android_pc\server.py --stop
)
if errorlevel 1 (
  echo SceneHub Server needs Python 3 with Tk, aiohttp and psutil.
  pause
)
