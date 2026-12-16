@echo off
rem Opens Dungeons Designer in your browser. Close this window to stop it.
if not exist "%~dp0server.py" (
  echo Unzip the whole download into a folder first, then run this from there.
  pause
  exit /b 1
)
python -c "import sys; sys.exit(sys.version_info < (3, 9))" 2>nul
if errorlevel 1 (
  echo Python 3.9 or newer is needed: https://www.python.org/downloads/
  echo Tick "Add python.exe to PATH" when installing it.
  pause
  exit /b 1
)
python -I "%~dp0server.py" --open
pause
