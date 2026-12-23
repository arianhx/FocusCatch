@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH="
set "PYTHONHOME="
set "PY=.venv\Scripts\python.exe"
echo Close FocusCatch before rebuilding. Your journal stays in Local AppData.
if not exist "%PY%" (
    uv venv --python 3.11 .venv
    if errorlevel 1 goto failed
)
uv pip install --python "%PY%" -r pyproject.toml --group dev
if errorlevel 1 goto failed
"%PY%" tools\build_windows.py
if errorlevel 1 goto failed
echo Done. Double-click FocusCatch on your desktop.
if /i not "%~1"=="--no-pause" pause
exit /b 0

:failed
echo Build failed. Check the error above, close FocusCatch and make sure uv is installed.
if /i not "%~1"=="--no-pause" pause
exit /b 1
