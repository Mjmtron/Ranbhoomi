@echo off
REM RANBHOOMI - Windows installer. Needs Python 3.10-3.12 from python.org ("Add Python to PATH" ticked).
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10, 3.11 or 3.12 from https://www.python.org/downloads/ and run this again.
  pause
  exit /b 1
)
echo Creating virtual environment...
python -m venv .venv
if errorlevel 1 ( echo Could not create the virtual environment. & pause & exit /b 1 )
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 ( echo Dependency installation failed. & pause & exit /b 1 )
echo.
echo Installation complete. Start the game with launch.bat
pause
