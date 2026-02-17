# Code Evaluator

[![Python Version](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)

> A CLI tool for evaluating code quality using LLMs.

Evaluates code across multiple dimensions: correctness, style, security, performance, and maintainability. Provides detailed feedback and scoring to help improve code quality.

## Motivation

I built Code Evaluator to explore how Large Language Models can be leveraged for automated code review. As developers, we often write code that works but may have blind spots when it comes to security vulnerabilities, performance optimizations, or edge cases. This tool uses AI to provide comprehensive, multi-dimensional feedback that goes beyond what traditional linters offer.

## Technical Highlights

This project demonstrates experience with:

- **Pydantic**: Type-safe data models with validation for configuration and results
- **Rich CLI**: Beautiful terminal output with progress bars, tables, and formatted panels
- **Anthropic API Integration**: Robust API client with fallback parsing for malformed LLM responses
- **Modern Python**: Type hints throughout, Python 3.13+ features, async-ready design
- **Testing**: Comprehensive test suite with 80+ tests using pytest and mocks
- **Developer Experience**: CLI tool with proper argument parsing, error handling, and exit codes

## Features

- **Repository-wide Evaluation**: Scan and evaluate all Python files in a directory
- **Multi-dimensional Scoring**: Correctness, style, security, performance, maintainability
- **Configurable Thresholds**: Set passing scores for your quality standards
- **Detailed Feedback**: Get specific suggestions for improvement per file
- **Summary Statistics**: See average scores and pass/fail counts across your codebase
- **JSON Output**: Export results for CI/CD integration or further processing

## Installation

### Prerequisites

- Python 3.13+
- API key from [z.ai](https://z.ai/) (or other Anthropic-compatible API)

### Clone and Install

```bash
# Clone (HTTPS)
git clone https://github.com/agatav13/code-evaluator.git
cd code-evaluator

# Or clone (SSH)
git clone git@github.com:agatav13/code-evaluator.git
cd code-evaluator

# Install (requires uv or pip)
uv pip install -e .
```

### Set Up API Key

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env and add your API key
# Get your key from: https://z.ai/
# ANTHROPIC_AUTH_TOKEN=your_api_key_here
```

## Quick Start

### Evaluate Code

```bash
# Evaluate current directory (all .py files)
code-eval

# Evaluate single file
code-eval path/to/file.py

# Evaluate folder
code-eval src/

# Add context for better evaluation
code-eval --context "This is a CLI tool for processing user data"

# Use custom threshold
code-eval --threshold 8.5

# JSON output for CI/CD
code-eval --json

# Verbose output (shows detailed feedback for all files)
code-eval --verbose
```

## CLI Reference

### `code-eval [path]`

Evaluate a file or directory.

| Option | Description |
|--------|-------------|
| `path` | File or directory to evaluate (default: current directory) |
| `-c, --context` | Additional context, requirements, or constraints |
| `--threshold` | Passing score threshold (default: from config or 8.0) |
| `--json` | Output results in JSON format (useful for CI/CD and agents) |
| `-v, --verbose` | Show detailed feedback for all files, including dimension scores |

## Evaluation Dimensions

| Dimension | Weight | Description |
|-----------|--------|-------------|
| correctness | 30% | Functional correctness, edge cases |
| security | 25% | SQL injection, command injection, etc. |
| style | 15% | PEP 8 compliance, formatting |
| performance | 15% | Algorithmic efficiency |
| maintainability | 15% | Type hints, documentation |

## Configuration

Edit `config.yaml` to customize defaults:

```yaml
models:
  default: "glm-4.7"
  api_base: "https://api.z.ai/api/anthropic"

evaluation:
  threshold: 8.0        # Passing score
  temperature: 0.3

  # Dimension weights (must sum to 1.0)
  dimensions:
    correctness: 0.30
    style: 0.15
    security: 0.25
    performance: 0.15
    maintainability: 0.15
```

## Development

### Running Tests

```bash
pytest
```

### Code Quality

```bash
# Format and lint
ruff check src/ --fix
ruff format src/

# Type check
ty check .
```

### Project Structure

```
code-evaluator/
├── src/code_evaluator/
│   ├── __init__.py       # Package initialization
│   ├── evaluator.py      # Core evaluation logic (CodeEvaluator class)
│   ├── types.py          # Pydantic models (EvaluationResult, EvaluationConfig, etc.)
│   ├── criteria.py       # Evaluation dimensions and scoring prompts
│   ├── config.py         # Configuration loading from config.yaml
│   └── cli.py            # Command-line interface (code-eval command)
├── tests/                # Test suite (80+ tests)
├── config.yaml           # Default configuration
└── pyproject.toml        # Project metadata and dependencies
```

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
