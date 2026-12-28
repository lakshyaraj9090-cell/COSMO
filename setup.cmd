@echo off
cd /d "%~dp0"
py -3.12 setup_cosmo.py %*
if errorlevel 1 (
  echo Setup failed. See the message above and README.md.
  pause
  exit /b 1
)
echo Setup complete. Launch COSMO.vbs to start.
pause
