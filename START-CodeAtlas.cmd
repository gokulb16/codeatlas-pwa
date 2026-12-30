@echo off
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
  py -3 "%~dp0start.py" --open
  if errorlevel 1 pause
  exit /b
)
where python >nul 2>&1
if not errorlevel 1 (
  python "%~dp0start.py" --open
  if errorlevel 1 pause
  exit /b
)
echo Python 3 was not found. Install Python 3 once, then run this launcher.
echo Alternatively, use the instructions in README.txt.
pause
