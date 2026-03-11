#!/usr/bin/env bash
# Start script for Smart Prescription OCR
set -euo pipefail

PORT="${PRESCRIPTION_OCR_PORT:-8026}"

echo "========================================"
echo "  Smart Prescription OCR"
echo "  Starting on port $PORT"
echo "========================================"

# Create directories
mkdir -p instance

# Install dependencies if needed
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

source venv/bin/activate 2>/dev/null || . venv/Scripts/activate 2>/dev/null || true
pip install -q -r requirements.txt

echo "Starting server..."
exec uvicorn app:app --host 0.0.0.0 --port "$PORT" --reload
