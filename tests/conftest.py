"""Shared fixtures and configuration for tests."""

import json
from unittest.mock import MagicMock

import pytest

from code_evaluator.types import EvaluationConfig


@pytest.fixture
def sample_code() -> str:
    """Sample Python code for testing."""
    return '''def calculate_sum(numbers: list[int]) -> int:
    """Calculate the sum of a list of numbers."""
    total = 0
    for num in numbers:
        total += num
    return total
'''


@pytest.fixture
def sample_eval_response() -> dict:
    """Sample evaluation response from the LLM."""
    return {
        "correctness": {"score": 9.0, "feedback": "Correct implementation"},
        "style": {"score": 8.0, "feedback": "Good style"},
        "security": {"score": 10.0, "feedback": "No security issues"},
        "performance": {"score": 7.5, "feedback": "Could use sum()"},
        "maintainability": {"score": 8.5, "feedback": "Well documented"},
        "overall_feedback": "Overall good code with minor improvements possible",
        "suggestions": ["Use built-in sum() function", "Add type hints for return"],
    }


@pytest.fixture
def mock_eval_response_text(sample_eval_response: dict) -> str:
    """Sample evaluation response as JSON text."""
    return json.dumps(sample_eval_response)


@pytest.fixture
def sample_config() -> EvaluationConfig:
    """Sample evaluation configuration."""
    return EvaluationConfig(
        threshold=7.5,
        model="test-model",
        temperature=0.3,
    )


@pytest.fixture
def mock_anthropic_response(sample_eval_response: dict) -> MagicMock:
    """Create a mock Anthropic API response."""
    mock_response = MagicMock()

    # The evaluator expects response.content to be a list of blocks with .text attribute
    content_block = MagicMock()
    content_block.text = json.dumps(sample_eval_response)
    mock_response.content = [content_block]

    return mock_response


@pytest.fixture
def mock_client(sample_eval_response: dict) -> MagicMock:
    """Create a mock Anthropic client."""
    # Create the mock response inline
    mock_response = MagicMock()
    content_block = MagicMock()
    content_block.text = json.dumps(sample_eval_response)
    content_block.__class__.__name__ = "ContentBlock"  # Make hasattr check work
    mock_response.content = [content_block]

    mock = MagicMock()
    mock.messages = MagicMock()
    mock.messages.create = MagicMock(return_value=mock_response)
    return mock
