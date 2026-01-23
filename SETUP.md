# Environment Setup for Testing

This guide will help you set up your environment to run the integration tests.

## Quick Setup

Run the setup script:

```bash
./setup_env.sh
```

This will:
1. Create a Python virtual environment (`venv/`)
2. Install all dependencies including pytest and pytest-cov
3. Install the package in editable mode

## Manual Setup

If you prefer to set up manually:

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip setuptools wheel

# Install package with dev dependencies
pip install -e ".[dev]"
```

## Running Tests

### Activate the environment first:
```bash
source venv/bin/activate
```

### Run all tests:
```bash
pytest tests/ -v
```

### Run with coverage:
```bash
pytest tests/ --cov=src/opencyclecoach --cov-report=html
```

### Run specific test files:
```bash
pytest tests/test_integration.py -v
pytest tests/test_models/ -v
pytest tests/test_builders/ -v
```

### Run integration tests only:
```bash
pytest tests/test_integration.py -v
```

### Use the convenience script:
```bash
./run_tests.sh
```

## Troubleshooting

### Network Issues
If you encounter network connectivity issues:
1. Check your internet connection
2. Verify DNS settings
3. Check firewall/proxy settings
4. Try using a different network

### Virtual Environment Issues
If the virtual environment doesn't activate:
```bash
# Remove and recreate
rm -rf venv
python3 -m venv venv
source venv/bin/activate
```

### Import Errors
If you get import errors when running tests:
```bash
# Make sure the package is installed in editable mode
pip install -e ".[dev]"
```

### Python Version
The project requires Python 3.8+. Check your version:
```bash
python3 --version
```

## Dependencies

The project requires:
- **Core**: pydantic, icalendar, python-dateutil, click
- **Dev**: pytest, pytest-cov, black, ruff, mypy

All dependencies are specified in `pyproject.toml`.
