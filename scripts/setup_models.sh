#!/usr/bin/env bash
# Download and install spaCy models and coreferee data.
set -euo pipefail

VENV_DIR="$(dirname "$0")/../.venv"

if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"

echo "Installing dependencies..."
pip install --upgrade pip
pip install -r "$(dirname "$0")/../requirements.txt"

echo "Downloading spaCy transformer model..."
python -m spacy download en_core_web_trf

echo "Installing coreferee English model..."
python -m coreferee install en

echo "Setup complete."
