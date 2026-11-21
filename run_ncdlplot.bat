@echo off
rem NCDL Plot on a Windows PC with Python 3.11+ (Anaconda is fine). First run installs into .venv here.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Installing NCDL Plot into .venv ...
  python -m venv .venv || goto :nopython
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\python -m pip install -e ".[gui]" || goto :fail
)
.venv\Scripts\python -m ncdlplot.cli.main gui %*
goto :eof
:nopython
echo Python was not found. Install Python 3.11+ (python.org or Anaconda) and run this file again.
pause
goto :eof
:fail
echo Installation failed. See the messages above.
pause
