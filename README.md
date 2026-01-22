# OpenCycleCoach

AI-powered cycling training plan generator that creates personalized training plans and exports them to Zwift and calendar formats.

## Features

- Personalized training plan generation based on athlete profile
- Support for multiple training zones (Endurance, Threshold, VO2 Max)
- Zwift (.zwo) file export
- Calendar (.ics) file export
- Constraint-based planning (rest days, intensity limits, etc.)
- Multi-week training blocks with progression

## Installation

```bash
pip install -e .
```

## Usage

```bash
coach --profile <profile_name>
```

## Project Structure

```
ai-cycling-coach/
├── src/opencyclecoach/    # Main package
├── tests/                  # Test suite
├── data/                   # User profiles, rules, state
└── output/                 # Generated files
```

## Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Format code
black src tests

# Lint code
ruff check src tests
```

## License

MIT
