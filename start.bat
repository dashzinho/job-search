@echo off
cd /d "%~dp0"
python jobs.py serve
if errorlevel 1 pause
