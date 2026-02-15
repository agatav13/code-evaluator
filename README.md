# Code Evaluator

> A CLI tool for evaluating code quality across entire repositories using LLMs.

Evaluates code across multiple dimensions: correctness, style, security, performance, and maintainability.

## Features

- **Repository-wide Evaluation**: Scan and evaluate all code files in a directory
- **Multi-dimensional Scoring**: Correctness, style, security, performance, maintainability
- **Configurable Thresholds**: Set passing scores for your quality standards
- **Detailed Feedback**: Get specific suggestions for improvement per file
- **JSON Output**: Export results for CI/CD integration

## Installation

### Prerequisites

- Python 3.13+
- API key from [z.ai](https://z.ai/) (or other Anthropic-compatible API)

### Clone

```bash
# Clone the repository
git clone <repo-url>
cd code-evaluator

# Install
uv pip install -e .
```

### Set Up API Key

The tool uses [z.ai](https://z.ai/) (Anthropic-compatible API) for evaluation.

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env and add your API key
# Get your key from: https://z.ai/
# ANTHROPIC_AUTH_TOKEN=your_api_key_here
```

## Quick Start

### Evaluate a Repository

```bash
# Evaluate current directory (all .py files)
code-eval repo

# Evaluate specific directory
code-eval repo /path/to/project

# With requirements context
code-eval repo -r "REST API server with authentication"

# JSON output for CI/CD
code-eval repo --json > results.json
```

### Evaluate a Single File

```bash
code-eval evaluate -f my_script.py
code-eval evaluate -f my_script.py -r "Parse CSV files"
```

### Refine Code (Iterative Improvement)

```bash
code-eval refine -f my_script.py
code-eval refine -f my_script.py --max-iterations 3
```

## CLI Reference

### `code-eval repo [directory]`

Evaluate all code files in a directory.

| Option | Description |
|--------|-------------|
| `directory` | Path to evaluate (default: `.`) |
| `-r, --requirements` | Requirements context |
| `--context` | Additional context |
| `--json` | Output as JSON |

### `code-eval evaluate -f <file>`

Evaluate a single file.

| Option | Description |
|--------|-------------|
| `-f, --file` | File to evaluate |
| `-c, --code` | Code as string |
| `-r, --requirements` | Requirements context |
| `--context` | Additional context |
| `--json` | Output as JSON |

### `code-eval refine -f <file>`

Iteratively refine code until threshold is met.

| Option | Description |
|--------|-------------|
| `-f, --file` | File to refine |
| `-c, --code` | Code as string |
| `-r, --requirements` | Requirements context |
| `--max-iterations` | Max iterations (default: 5) |
| `--json` | Output as JSON |

## Evaluation Dimensions

| Dimension | Weight | Description |
|-----------|--------|-------------|
| Correctness | 30% | Functional correctness, edge cases |
| Security | 25% | SQL injection, command injection, etc. |
| Style | 15% | PEP 8 compliance, formatting |
| Performance | 15% | Algorithmic efficiency |
| Maintainability | 15% | Type hints, documentation |

## Configuration

Edit `config.yaml` to customize defaults:

```yaml
models:
  default: "glm-4.7"
  api_base: "https://api.z.ai/api/anthropic"

evaluation:
  threshold: 7.0        # Passing score
  max_iterations: 5
  temperature: 0.3

  dimensions:
    correctness: 0.30
    style: 0.15
    security: 0.25
    performance: 0.15
    maintainability: 0.15
```
