@echo off
setlocal
cd /d "%~dp0"
set "PYTHONHOME="
set "PYTHONPATH="
python.exe -B -c "import aiohttp, psutil, tkinter" >nul 2>&1
if errorlevel 1 (
 "%SystemRoot%\py.exe" -3 -B android_pc\connect.py
) else (
 python.exe -B android_pc\connect.py
)
if errorlevel 1 (
 echo SceneHub requires Python with aiohttp, psutil and Tk. See the Android guide.
 if /i not "%1"=="silent" pause
)
