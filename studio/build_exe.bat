@echo off
rem Builds dist\Twinspect.exe (one file, no Python needed on the target PC).
rem Needs uv (https://docs.astral.sh/uv/) or pip install pyinstaller.
cd /d "%~dp0.."
where uv >nul 2>nul
if errorlevel 1 goto pip
uv run --no-project --with pyinstaller pyinstaller --noconfirm --onefile --windowed --name Twinspect --icon NONE --add-data "studio\web;studio\web" --paths mcp-servers\twinspect studio\exe_main.py
goto done
:pip
python -m PyInstaller --noconfirm --onefile --windowed --name Twinspect --add-data "studio\web;studio\web" --paths mcp-servers\twinspect studio\exe_main.py
:done
echo.
echo Built: dist\Twinspect.exe
pause
