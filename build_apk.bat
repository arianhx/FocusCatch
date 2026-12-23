@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH="
set "PYTHONHOME="
set "PY=.venv\Scripts\python.exe"
if not exist ".venv\Scripts\flet.exe" (
    echo Run build.bat first to install the pinned Flet tools.
    goto failed
)
"%PY%" -u tools\build_android.py
if errorlevel 1 goto failed
echo Done. Your APK is in build\apk\FocusCatch.apk
if /i not "%~1"=="--no-pause" pause
exit /b 0

:failed
echo Android build failed. No new APK was published.
if /i not "%~1"=="--no-pause" pause
exit /b 1
