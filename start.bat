@echo off
cd /d "%~dp0"
python -c "import reportlab, openpyxl, pypdf" 2>nul
if errorlevel 1 (
  echo First start: installing what draws the PDFs and reads your CV ^(reportlab, openpyxl, pypdf^)...
  python -m pip install --user -r requirements.txt
)
python jobs.py serve
if errorlevel 1 pause
