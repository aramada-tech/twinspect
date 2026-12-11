@echo off
rem Twinspect - double-click to open the window, or: Twinspect.bat LEFT RIGHT
setlocal
cd /d "%~dp0..\mcp-servers\twinspect"
where py >nul 2>nul && (start "" /b pyw -m twinspect %* & exit /b)
where pythonw >nul 2>nul && (start "" /b pythonw -m twinspect %* & exit /b)
where python >nul 2>nul && (python -m twinspect %* & exit /b)
echo Python 3.9 or newer is needed: https://www.python.org/downloads/
pause
