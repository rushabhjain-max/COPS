@echo off
title COPS-4 Tactical AI Surveillance & Crime Map Server
echo ========================================================
echo   COPS-4: Crime Optimization & Predictive Surveillance
echo   Version: 4.0 (Full Turnkey Release)
echo ========================================================
echo.

:: Activate virtual environment if present
if exist ".venv\Scripts\activate.bat" (
    echo Activating Python virtual environment (.venv)...
    call .venv\Scripts\activate.bat
)

echo Starting FastAPI & Uvicorn Engine on http://0.0.0.0:8000 ...
echo Press Ctrl+C in this terminal window to halt the server.
echo.

python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
pause
