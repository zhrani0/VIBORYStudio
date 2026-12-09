@echo off
setlocal
cd /d "%~dp0"
title VIBORY Studio - Setup

rem ---------- find a real Python ----------
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if defined PY goto :have_py
python -c "import sys" >nul 2>nul && set "PY=python"
if defined PY goto :have_py

echo Python is not installed. Installing Python 3.12 with winget...
winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
echo.
echo Done. Please CLOSE this window and double-click Run.bat again.
pause
exit /b

:have_py
rem ---------- virtual environment ----------
if exist ".venv\Scripts\python.exe" goto :have_venv
echo [1/3] Creating environment...
%PY% -m venv .venv
if errorlevel 1 goto :fail

:have_venv
if exist ".venv\deps_v3.txt" goto :have_deps
echo [2/3] Installing interface library - one time only...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :fail
echo ok> ".venv\deps_v3.txt"

:have_deps
rem ---------- FFmpeg ----------
if exist "ffmpeg\bin\ffmpeg.exe" goto :run
echo [3/3] Downloading FFmpeg - one time only, about 150 MB...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; $u='https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip'; Invoke-WebRequest -Uri $u -OutFile 'ff.zip'; Expand-Archive 'ff.zip' -DestinationPath 'ff_tmp' -Force; $d = Get-ChildItem 'ff_tmp' -Directory | Select-Object -First 1; Move-Item $d.FullName 'ffmpeg'; Remove-Item 'ff.zip'; Remove-Item 'ff_tmp' -Recurse -Force"
if not exist "ffmpeg\bin\ffmpeg.exe" goto :fail

:run
start "" ".venv\Scripts\pythonw.exe" "%~dp0app.py"
exit /b

:fail
echo.
echo Something went wrong. Check your internet connection and try again.
pause
exit /b 1
