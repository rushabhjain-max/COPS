#!/bin/bash
echo "========================================================"
echo "  COPS-4: AI Surveillance & Crime Prediction System"
echo "  Automated Environment Setup & Dependency Installer"
echo "========================================================"
echo ""

# 1. Check Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] python3 is not installed or not in PATH."
    exit 1
fi

echo "[1/4] Python detected: $(python3 --version)"

# 2. Virtual Environment
if [ ! -d ".venv" ]; then
    echo "[2/4] Creating virtual environment (.venv)..."
    python3 -m venv .venv
fi

source .venv/bin/activate

# 3. Dependencies
echo "[3/4] Installing dependencies from requirements.txt..."
pip install --upgrade pip
pip install -r requirements.txt

# 4. Environment
if [ ! -f ".env" ] && [ -f ".env.example" ]; then
    echo "[4/4] Creating .env from .env.example..."
    cp .env.example .env
fi

echo "========================================================"
echo "  SETUP COMPLETED! Run ./start.sh to launch the system."
echo "========================================================"
