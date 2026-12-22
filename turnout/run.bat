@echo off
rem Starts Turnout on Windows. Double-click this file.
rem The first run sets up a private Python environment (.venv) and needs the internet once.
rem After that it starts without the internet.
setlocal
cd /d "%~dp0"

set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

if not defined PY (
    call :find_python
    if not defined PYTHON_CMD goto :no_python
    echo Setting up Turnout for the first time. This takes a minute or two.
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 goto :venv_failed
    set "PY=.venv\Scripts\python.exe"
)

"%PY%" -c "import PySide6.QtWidgets" >nul 2>&1
if errorlevel 1 (
    echo Installing the Qt library. This needs the internet once.
    "%PY%" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto :install_failed
)

"%PY%" -m turnout %*
if errorlevel 1 (
    echo.
    echo Turnout stopped with an error. The message above says why.
    pause
)
exit /b %errorlevel%

:find_python
rem Try the Windows launcher first, then python on the PATH. Accept 3.11 or newer only.
set "PYTHON_CMD="
for %%C in ("py -3" "python" "python3") do (
    if not defined PYTHON_CMD (
        %%~C -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1
        if not errorlevel 1 set "PYTHON_CMD=%%~C"
    )
)
exit /b 0

:no_python
echo.
echo Turnout needs Python 3.11 or newer, and this computer does not have it.
echo Install it from https://www.python.org/downloads/ . On the first screen of the
echo installer, tick "Add python.exe to PATH". Then double-click run.bat again.
echo If Python is installed but older than 3.11, install the newer version the same way.
echo.
pause
exit /b 1

:venv_failed
echo.
echo Could not create the .venv folder. Check that this folder is not read-only,
echo then try again.
echo.
pause
exit /b 1

:install_failed
echo.
echo The Qt library could not be installed. Check the internet connection and try again.
echo.
pause
exit /b 1
