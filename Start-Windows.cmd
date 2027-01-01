@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -B dashboard.py --open
  goto :end
)
where python >nul 2>nul
if not errorlevel 1 (
  python -B dashboard.py --open
  goto :end
)
echo Python 3.10 or newer is required. No automatic install.
:end
pause
