"""Evaluation criteria and prompts for code quality assessment."""

from __future__ import annotations

import textwrap

# Module public API
__all__ = [
    "DIMENSION_DESCRIPTIONS",
    "DEFAULT_DIMENSION_WEIGHTS",
    "get_evaluation_prompt",
    "SYSTEM_PROMPTS",
    "EVALUATION_PROMPT_TEMPLATE",
]

# Python-specific evaluation dimensions with descriptions
DIMENSION_DESCRIPTIONS: dict[str, str] = {
    "correctness": """Does the code correctly implement the intended functionality?
    - Functional correctness: Does it do what it's supposed to do?
    - Edge cases: Does it handle empty inputs, None values, boundary conditions?
    - Logic errors: Are there any obvious bugs or logical flaws?
    - Output correctness: Does it produce the expected output format?""",
    "style": """Does the code follow PEP 8 and Python style guidelines?
    - Naming conventions: Are variables/functions named properly (snake_case)?
    - Import organization: Are imports grouped correctly (stdlib, third-party, local)?
    - Docstrings: Do functions have proper docstrings (Google/NumPy style)?
    - Whitespace: Is spacing consistent (4-space indentation, no trailing whitespace)?
    - Code formatting: Is the code readable and well-formatted?""",
    "security": """Does the code have security vulnerabilities?
    - SQL injection: Are database queries parameterized?
    - Command injection: Is user input sanitized before shell commands?
    - Path traversal: Are file paths validated?
    - Credential exposure: Are API keys/hardcoded secrets avoided?
    - Input validation: Is user input properly validated?
    - Cryptographic issues: Are secure algorithms used for encryption/hashing?""",
    "performance": """Is the code performant and efficient?
    - Algorithmic complexity: Are efficient algorithms used (O(n log n) vs O(n²))?
    - Data structures: Are appropriate data structures used (sets for lookups, etc.)?
    - Unnecessary operations: Are there redundant computations or loops?
    - Memory usage: Is memory usage reasonable (no obvious leaks or waste)?
    - I/O efficiency: Are file/network operations batched or optimized?
    - Caching: Could caching improve performance where applicable?""",
    "maintainability": """Is the code maintainable and readable?
    - Type hints: Are function signatures annotated with types?
    - Function length: Are functions focused and under ~50 lines?
    - Modularity: Is the code organized into logical functions/classes?
    - Clear naming: Do variable/function names clearly indicate their purpose?
    - Comments: Are complex sections explained with clear comments?
    - Coupling: Is the code loosely coupled with clear interfaces?""",
    "error_handling": """Does the code handle errors appropriately?
    - Exception handling: Are specific exceptions caught and handled?
    - Logging: Are errors logged with useful context?
    - Input validation: Are function arguments validated?
    - Fail-fast: Does the code fail early with clear error messages?
    - Resource cleanup: Are resources (files, connections) properly closed?
    - Error propagation: Are errors propagated appropriately to callers?""",
    "python_best_practices": """Does the code follow Python best practices?
    - Context managers: Are resources managed with 'with' statements?
    - Comprehensions: Are list/dict/set comprehensions used where appropriate?
    - Standard library: Are stdlib modules used instead of reinventing?
    - Dunder methods: Are __repr__, __eq__ etc. implemented when needed?
    - Type checking: Does code pass mypy or similar type checkers?
    - Linting: Does code pass ruff, pylint, or similar linters?""",
}


# Default dimension weights (must sum to 1.0)
DEFAULT_DIMENSION_WEIGHTS: dict[str, float] = {
    "correctness": 0.30,
    "style": 0.15,
    "security": 0.25,
    "performance": 0.15,
    "maintainability": 0.15,
}

# Evaluation prompt template
EVALUATION_PROMPT_TEMPLATE = textwrap.dedent("""\
    You are an expert code reviewer specializing in {language} code quality.
    Your task is to evaluate the provided code thoroughly and provide constructive feedback.

## Evaluation Dimensions

{dimensions_text}

## Code to Evaluate

```{language}
{code}
```
{context_text}

## Instructions

1. Evaluate the code on each dimension listed above
2. Provide a score from 0.0 to 10.0 for each dimension
3. Provide specific, actionable feedback
4. Suggest concrete improvements

## Response Format

CRITICAL: Respond ONLY with valid JSON. Ensure all strings are properly escaped:
- Newlines must be \\n (not literal newlines)
- Tabs must be \\t (not literal tabs)
- Quotes must be \\" (not literal quotes)

Use this exact format:

{{
    "correctness": {{"score": 8.5, "feedback": "Specific feedback here"}},
    "style": {{"score": 7.0, "feedback": "Specific feedback here"}},
    "security": {{"score": 9.0, "feedback": "Specific feedback here"}},
    "performance": {{"score": 8.0, "feedback": "Specific feedback here"}},
    "maintainability": {{"score": 7.5, "feedback": "Specific feedback here"}},
    "overall_feedback": "General summary of code quality",
    "suggestions": [
        "First specific improvement suggestion",
        "Second specific improvement suggestion"
    ]
}}

Be thorough but fair. A score of 10 means perfect code with no improvements needed.
A score of 7-8 is good code with minor improvements suggested.
A score of 5-6 is functional code with clear areas for improvement.
A score below 5 indicates significant issues.""")


def get_evaluation_prompt(
    code: str,
    context: str = "",
    language: str = "python",
    dimensions: list[str] | None = None,
) -> str:
    """Generate the evaluation prompt for the LLM.

    Args:
        code: The code to evaluate
        context: Additional context about the code (from --context flag)
        language: Programming language
        dimensions: List of dimensions to evaluate (default: all)

    Returns:
        The formatted evaluation prompt

    Raises:
        ValueError: If an invalid dimension is requested
    """
    if dimensions is None:
        dimensions = list(DEFAULT_DIMENSION_WEIGHTS.keys())

    # Validate dimensions
    invalid_dims = [d for d in dimensions if d not in DIMENSION_DESCRIPTIONS]
    if invalid_dims:
        raise ValueError(f"Invalid dimensions: {invalid_dims}")

    dimension_sections = []
    for dim in dimensions:
        if dim in DIMENSION_DESCRIPTIONS:
            dimension_sections.append(f"### {dim.title()}\n{DIMENSION_DESCRIPTIONS[dim]}")

    dimensions_text = "\n\n".join(dimension_sections)
    context_text = f"\n**Context:** {context}" if context else ""

    return EVALUATION_PROMPT_TEMPLATE.format(
        language=language,
        dimensions_text=dimensions_text,
        code=code,
        context_text=context_text,
    )


# System prompts for different use cases
SYSTEM_PROMPTS: dict[str, str] = {
    "evaluation": (
        "You are an expert code reviewer with deep knowledge of software engineering best "
        "practices, Python idioms, security considerations, and performance optimization. "
        "Provide thorough, constructive, and actionable feedback to help improve code quality. "
        "Always respond with valid JSON only - no markdown formatting, no code blocks, no "
        "explanations outside the JSON. Ensure all JSON strings are properly escaped."
    ),
}
