@echo off
rem Builds DungeonsDesigner.exe here. Needs Python 3 and: python -m pip install pyinstaller pywebview
cd /d "%~dp0"
python -m PyInstaller --onefile --noconsole --clean --noconfirm --name DungeonsDesigner --specpath build ^
  --paths "%~dp0Editor" --add-data "%~dp0Editor\web;web" --add-data "%~dp0Editor\gamemod;gamemod" ^
  --add-data "%~dp0Editor\blockids.json;." --add-data "%~dp0Editor\stagekeys.json;." --add-data "%~dp0Editor\kitblocks.json;." Editor\app.py || exit /b 1
copy /y dist\DungeonsDesigner.exe . >nul || (echo Close Dungeons Designer and run this again. & exit /b 1)
copy /y LICENSE dist\LICENSE.txt >nul
for /f "delims=" %%p in ('python -c "import sys; print(sys.base_prefix)"') do copy /y "%%p\LICENSE.txt" "dist\Python LICENSE.txt" >nul
python licences.py
echo Built DungeonsDesigner.exe
