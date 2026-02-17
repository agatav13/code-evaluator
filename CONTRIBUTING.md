# Contributing

Thanks for your interest in contributing! This is a personal project, but feedback and suggestions are welcome.

## Development Setup

```bash
# Install in editable mode with dev dependencies
uv pip install -e ".[dev]"

# Run tests
pytest

# Format and lint
ruff check src/ --fix
ruff format src/

# Type check
ty check .
```

## Code Style

- Line length: 100 characters
- Python 3.13+
- Type hints for public functions
- Docstrings in Google style

Feel free to open an issue or PR if you find a bug or have a suggestion!
