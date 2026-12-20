@echo off
setlocal
cd /d "%~dp0"
py -3 -c "import sys; sys.version_info >= (3, 9) or sys.exit('Python 3.9 or newer is required')"
if errorlevel 1 exit /b 1
py -3 -m venv .flash-venv
if errorlevel 1 exit /b 1
.flash-venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 exit /b 1
.flash-venv\Scripts\python.exe flash.py %*
exit /b %errorlevel%
