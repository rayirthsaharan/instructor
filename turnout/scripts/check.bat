@echo off
rem Lint, types and tests, the way the team runs them before sharing a change.
rem   scripts\check.bat          everything except the slow screen tests
rem   scripts\check.bat --all    everything, including the screen tests (several minutes)
setlocal
cd /d "%~dp0.."
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat

echo == Lint
ruff check . || goto :failed
ruff format --check . || goto :failed
echo == Types
mypy turnout || goto :failed
echo == Logic tests
pytest -q --ignore=tests/ui || goto :failed
if "%~1"=="--all" (
  echo == Screen tests
  set QT_QPA_PLATFORM=offscreen
  pytest -q tests/ui || goto :failed
)
echo All checks passed.
exit /b 0

:failed
echo A check failed. See the messages above.
exit /b 1
