@echo off
rem Builds main.dll with Visual Studio 2022 (x64). Output goes next to this file.
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d "%~dp0"
cl /nologo /LD /O2 /W3 /EHsc fix.cpp /Fe:main.dll /link /DLL
