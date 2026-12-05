#!/bin/bash
echo "========================================================"
echo "  COPS-4: Crime Optimization & Predictive Surveillance"
echo "  Starting FastAPI Server on http://0.0.0.0:8000"
echo "========================================================"
echo ""

if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
fi

python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
