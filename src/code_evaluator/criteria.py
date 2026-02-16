"""Evaluation criteria and prompts for code quality assessment."""

# Python-specific evaluation dimensions with descriptions
DIMENSION_DESCRIPTIONS: dict[str, str] = {
    "correctness": """Does the code correctly implement the requirements?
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


def get_evaluation_prompt(
    code: str,
    requirements: str = "",
    context: str = "",
    language: str = "python",
    dimensions: list[str] | None = None,
) -> str:
    """Generate the evaluation prompt for the LLM.

    Args:
        code: The code to evaluate
        requirements: What the code should do
        context: Additional context
        language: Programming language
        dimensions: List of dimensions to evaluate (default: all)

    Returns:
        The formatted evaluation prompt
    """
    if dimensions is None:
        dimensions = list(DEFAULT_DIMENSION_WEIGHTS.keys())

    dimension_sections = []
    for dim in dimensions:
        if dim in DIMENSION_DESCRIPTIONS:
            dimension_sections.append(f"### {dim.title()}\n{DIMENSION_DESCRIPTIONS[dim]}")

    dimensions_text = "\n\n".join(dimension_sections)

    requirements_text = f"\n**Requirements:** {requirements}" if requirements else ""
    context_text = f"\n**Context:** {context}" if context else ""

    prompt = f"""You are an expert code reviewer specializing in {language} code quality.
Your task is to evaluate the provided code thoroughly and provide constructive feedback.

## Evaluation Dimensions

{dimensions_text}

## Code to Evaluate

```{language}
{code}
```
{requirements_text}{context_text}

## Instructions

1. Evaluate the code on each dimension listed above
2. Provide a score from 0.0 to 10.0 for each dimension
3. Provide specific, actionable feedback
4. Suggest concrete improvements

## Response Format

Respond ONLY with valid JSON in this exact format:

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
A score below 5 indicates significant issues."""

    return prompt


def get_refinement_prompt(
    code: str,
    feedback: str,
    requirements: str = "",
    context: str = "",
) -> str:
    """Generate the refinement prompt for the LLM.

    Args:
        code: The current code to improve
        feedback: Feedback from previous evaluation
        requirements: What the code should do
        context: Additional context

    Returns:
        The formatted refinement prompt
    """
    requirements_text = f"\n**Requirements:** {requirements}" if requirements else ""
    context_text = f"\n**Context:** {context}" if context else ""

    prompt = f"""You are an expert Python developer tasked with improving code based on feedback.

## Current Code

```python
{code}
```
{requirements_text}{context_text}

## Feedback to Address

{feedback}

## Instructions

1. Address each piece of feedback in your improved code
2. Maintain the same functionality - do not change the interface/behavior
3. Follow PEP 8 style guidelines
4. Add type hints where appropriate
5. Include docstrings for functions/classes
6. Handle edge cases and errors properly

## Response Format

Respond ONLY with valid JSON in this exact format:

{{
    "improved_code": "Complete improved code here",
    "explanation": "Brief explanation of changes made"
}}

Return the full, complete improved code - not just snippets."""

    return prompt


# System prompts for different use cases
SYSTEM_PROMPTS: dict[str, str] = {
    "evaluation": (
        "You are an expert code reviewer with deep knowledge of software engineering best "
        "practices, Python idioms, security considerations, and performance optimization. "
        "Provide thorough, constructive, and actionable feedback to help improve code quality."
    ),
    "refinement": (
        "You are an expert Python developer focused on writing clean, secure, performant, "
        "and maintainable code. When improving code, prioritize correctness and security "
        "while maintaining readability and following Python best practices."
    ),
}
