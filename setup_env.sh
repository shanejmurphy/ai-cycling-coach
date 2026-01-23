#!/bin/bash
# Setup script for OpenCycleCoach development environment

set -e

echo "Setting up OpenCycleCoach development environment..."

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip, setuptools, and wheel
echo "Upgrading pip, setuptools, and wheel..."
pip install --upgrade pip setuptools wheel

# Install the package in editable mode with dev dependencies
echo "Installing OpenCycleCoach with dev dependencies..."
pip install -e ".[dev]"

echo ""
echo "✅ Environment setup complete!"
echo ""
echo "To activate the environment, run:"
echo "  source venv/bin/activate"
echo ""
echo "To run tests, use:"
echo "  pytest tests/ -v"
echo "  pytest tests/ --cov=src/opencyclecoach --cov-report=html"
echo ""
