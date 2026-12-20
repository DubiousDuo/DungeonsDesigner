@echo off
rem Saves the game's debug output (its own log lines) to gamelog.txt next to this file.
rem Start this BEFORE the game. Press Ctrl+C here when you are done. Close DebugView or any debugger first.
cd /d "%~dp0"
python debugcapture.py --process Dungeons-Win64-Shipping.exe --out gamelog.txt
pause
