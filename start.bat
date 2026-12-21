@echo off
rem Starts the job search app (the first time it sets itself up). See start.py.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 start.py %* & goto done)
where python >nul 2>nul && (python start.py %* & goto done)
echo Python is not on this computer. Get it from https://www.python.org/downloads/ (tick "Add python.exe to PATH"), then start this again.
:done
if errorlevel 1 pause
