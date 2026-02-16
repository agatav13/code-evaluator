# Code Evaluator

> A CLI tool for evaluating code quality using LLMs.

Evaluates code across multiple dimensions: correctness, style, security, performance, and maintainability. Provides an iterative refinement process that improves code through AI-driven feedback loops.

## Features

- **Repository-wide Evaluation**: Scan and evaluate all Python files in a directory
- **Iterative Refinement**: Automatically improve code through AI feedback loops
- **Multi-dimensional Scoring**: Correctness, style, security, performance, maintainability
- **Configurable Thresholds**: Set passing scores for your quality standards
- **Detailed Feedback**: Get specific suggestions for improvement per file
- **Summary Statistics**: See average scores and pass/fail counts across your codebase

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

### Evaluate Code

```bash
# Evaluate current directory (all .py files)
code-eval

# Evaluate single file
code-eval path/to/file.py

# Evaluate folder
code-eval src/

# Add context/requirements for better evaluation
code-eval --context "This is a CLI tool for processing user data"
```

### Refine Code (Iterative Improvement)

```bash
# Refine a single file
code-eval file.py --refine

# Refine all files in a directory
code-eval src/ --refine

# With max iterations for refinement
code-eval file.py --refine --max-iterations 3

# With context and custom threshold
code-eval file.py --refine --context "API endpoint" --threshold 8.0
```

## CLI Reference

### `code-eval [path]`

Evaluate a file or directory.

| Option | Description |
|--------|-------------|
| `path` | File or directory to evaluate (default: current directory) |
| `-c, --context` | Additional context, requirements, or constraints |
| `--refine` | Iteratively refine code instead of just evaluating |
| `--max-iterations` | Maximum refinement iterations (default: 5) |
| `--threshold` | Passing score threshold (default: from config or 7.0) |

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
