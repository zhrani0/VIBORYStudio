@echo off
setlocal
cd /d "%~dp0"
title VIBORY Studio - GPU captions (optional)
if not exist ".venv\Scripts\python.exe" (
  echo Run Run.bat once first.
  pause
  exit /b 1
)
echo Installing NVIDIA libraries so captions run on your graphics card - about 1 GB...
".venv\Scripts\python.exe" -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"
echo.
echo Done. Captions will now use your NVIDIA card when possible (otherwise the CPU).
pause
