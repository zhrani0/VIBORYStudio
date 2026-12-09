@echo off
setlocal
cd /d "%~dp0"
title VIBORY Studio - Build EXE

if not exist ".venv\Scripts\python.exe" (
  echo Run Run.bat once first, then run this file.
  pause
  exit /b 1
)
if not exist "ffmpeg\bin\ffmpeg.exe" (
  echo Run Run.bat once first so FFmpeg gets downloaded.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -m pip install pyinstaller
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed --collect-data cv2 --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime --collect-all tokenizers --name VIBORYStudio --icon icon.ico app.py
if errorlevel 1 goto :fail

xcopy "luts" "dist\VIBORYStudio\luts\" /E /I /Y >nul
xcopy "ffmpeg" "dist\VIBORYStudio\ffmpeg\" /E /I /Y >nul
copy /Y "avatar.png" "dist\VIBORYStudio\avatar.png" >nul
xcopy "fonts" "dist\VIBORYStudio\fonts\" /E /I /Y >nul

echo.
echo Done! Your program is in:  dist\VIBORYStudio\VIBORYStudio.exe
echo You can copy the whole dist\VIBORYStudio folder anywhere.
explorer "dist\VIBORYStudio"
pause
exit /b

:fail
echo Build failed.
pause
exit /b 1
