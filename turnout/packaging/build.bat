@echo off
rem Builds the Turnout app for Windows into packaging\dist\Turnout.
rem Needs Python 3.11 or newer and the internet once (to install the build tools).
setlocal
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
    set "PYTHON_CMD="
    for %%C in ("py -3" "python" "python3") do (
        if not defined PYTHON_CMD (
            %%~C -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1
            if not errorlevel 1 set "PYTHON_CMD=%%~C"
        )
    )
    if not defined PYTHON_CMD goto :no_python
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 goto :failed
)

".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt pyinstaller==6.22.3
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" packaging\make_icon.py
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m PyInstaller packaging\turnout.spec --noconfirm --clean --distpath packaging\dist --workpath packaging\build
if errorlevel 1 goto :failed

echo Checking the built app...
"packaging\dist\Turnout\Turnout.exe" --self-check
if errorlevel 1 goto :failed

echo.
echo Done. The app is in packaging\dist\Turnout. Copy that folder to any computer; no Python is needed there.
pause
exit /b 0

:no_python
echo.
echo Turnout needs Python 3.11 or newer to build. Install it from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" on the first screen of the installer.
pause
exit /b 1

:failed
echo.
echo The build did not finish. The message above says why.
pause
exit /b 1
