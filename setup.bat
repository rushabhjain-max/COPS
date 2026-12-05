@echo off
title COPS-4 Automated Environment Setup
echo ========================================================
echo   COPS-4: AI Surveillance & Crime Prediction System
echo   Automated Environment Setup & Dependency Installer
echo ========================================================
echo.

:: 1. Check Python installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH!
    echo Please install Python 3.10, 3.11, or 3.12 from python.org
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

echo [1/4] Python detected successfully:
python --version
echo.

:: 2. Create virtual environment if not present
if not exist ".venv" (
    echo [2/4] Creating virtual environment (.venv)...
    python -m venv .venv
    if %errorlevel% neq 0 (
        echo [WARNING] Could not create virtual environment. Falling back to global Python.
    ) else (
        echo [2/4] Virtual environment created successfully.
    )
) else (
    echo [2/4] Existing virtual environment found (.venv).
)
echo.

:: 3. Activate virtual environment if available
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
    set PYTHON_CMD=python
) else (
    set PYTHON_CMD=python
)

:: 4. Upgrade pip & Install requirements
echo [3/4] Installing all required dependencies from requirements.txt...
%PYTHON_CMD% -m pip install --upgrade pip
%PYTHON_CMD% -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install some dependencies. Please check your internet connection.
    pause
    exit /b 1
)
echo.

:: 5. Ensure .env exists
if not exist ".env" (
    if exist ".env.example" (
        echo [4/4] Creating .env from .env.example...
        copy .env.example .env >nul
    )
) else (
    echo [4/4] Configuration file .env is present.
)
echo.

echo ========================================================
echo   SETUP COMPLETED SUCCESSFULLY! 100%% READY.
echo   To start the system, run: start.bat
echo   Or run: python -m uvicorn main:app --host 0.0.0.0 --port 8000
echo ========================================================
echo.
pause
