#!/bin/bash
# Script to run tests with the virtual environment

set -e

# Activate virtual environment
if [ -d "venv" ]; then
    source venv/bin/activate
else
    echo "Error: Virtual environment not found. Run ./setup_env.sh first."
    exit 1
fi

# Run tests
echo "Running tests..."
pytest tests/ -v "$@"
