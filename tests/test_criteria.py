"""Tests for evaluation criteria and prompts."""

import pytest

from code_evaluator.criteria import (
    DEFAULT_DIMENSION_WEIGHTS,
    DIMENSION_DESCRIPTIONS,
    SYSTEM_PROMPTS,
    get_evaluation_prompt,
)


class TestDimensionDescriptions:
    """Tests for DIMENSION_DESCRIPTIONS."""

    def test_has_all_expected_dimensions(self) -> None:
        """Test that all expected dimensions are present."""
        expected = {
            "correctness",
            "style",
            "security",
            "performance",
            "maintainability",
            "error_handling",
            "python_best_practices",
        }
        assert set(DIMENSION_DESCRIPTIONS.keys()) == expected

    def test_descriptions_are_non_empty(self) -> None:
        """Test that all dimension descriptions are non-empty."""
        for dim, description in DIMENSION_DESCRIPTIONS.items():
            assert description.strip(), f"Description for {dim} is empty"
            assert len(description) > 50, f"Description for {dim} is too short"


class TestDefaultDimensionWeights:
    """Tests for DEFAULT_DIMENSION_WEIGHTS."""

    def test_weights_sum_to_one(self) -> None:
        """Test that default weights sum to 1.0."""
        total = sum(DEFAULT_DIMENSION_WEIGHTS.values())
        assert abs(total - 1.0) < 0.01, f"Weights sum to {total}, expected 1.0"

    def test_has_all_expected_weights(self) -> None:
        """Test that all expected dimensions have weights."""
        expected = {"correctness", "style", "security", "performance", "maintainability"}
        assert set(DEFAULT_DIMENSION_WEIGHTS.keys()) == expected

    def test_weights_are_positive(self) -> None:
        """Test that all weights are positive."""
        for dim, weight in DEFAULT_DIMENSION_WEIGHTS.items():
            assert weight > 0, f"Weight for {dim} is not positive: {weight}"


class TestSystemPrompts:
    """Tests for SYSTEM_PROMPTS."""

    def test_has_evaluation_prompt(self) -> None:
        """Test that evaluation system prompt exists."""
        assert "evaluation" in SYSTEM_PROMPTS
        assert len(SYSTEM_PROMPTS["evaluation"]) > 50


class TestGetEvaluationPrompt:
    """Tests for get_evaluation_prompt function."""

    def test_basic_prompt_generation(self) -> None:
        """Test generating a basic evaluation prompt."""
        code = "def hello(): print('world')"
        prompt = get_evaluation_prompt(code=code)

        assert "expert code reviewer" in prompt.lower()
        assert "hello()" in prompt
        assert "print('world')" in prompt
        assert "correctness" in prompt.lower()
        assert "style" in prompt.lower()
        assert "security" in prompt.lower()

    def test_prompt_with_context(self) -> None:
        """Test prompt generation with additional context."""
        code = "def process(data): return data"
        context = "This is a CLI tool for data processing"
        prompt = get_evaluation_prompt(code=code, context=context)

        assert "CLI tool for data processing" in prompt
        assert "Context:" in prompt

    def test_prompt_without_context(self) -> None:
        """Test prompt generation without context doesn't include Context section."""
        code = "def foo(): pass"
        prompt = get_evaluation_prompt(code=code, context="")

        # Should not have a Context: header
        assert "**Context:**" not in prompt

    def test_prompt_with_custom_dimensions(self) -> None:
        """Test prompt generation with custom dimension subset."""
        code = "def test(): pass"
        prompt = get_evaluation_prompt(code=code, dimensions=["correctness", "style"])

        assert "correctness" in prompt.lower()
        assert "style" in prompt.lower()
        # Should not include other dimensions' descriptions
        assert "security" not in prompt.lower() or prompt.lower().count("security") < 2

    def test_prompt_with_custom_language(self) -> None:
        """Test prompt generation with custom programming language."""
        code = "function test() { return 1; }"
        prompt = get_evaluation_prompt(code=code, language="javascript")

        assert "javascript" in prompt.lower()
        assert "```javascript" in prompt

    def test_invalid_dimension_raises_error(self) -> None:
        """Test that invalid dimension names raise ValueError."""
        code = "def test(): pass"

        with pytest.raises(ValueError, match="Invalid dimensions"):
            get_evaluation_prompt(code=code, dimensions=["invalid_dimension"])

    def test_prompt_contains_response_format(self) -> None:
        """Test that prompt includes JSON response format instructions."""
        code = "def test(): pass"
        prompt = get_evaluation_prompt(code=code)

        assert "JSON" in prompt
        assert "score" in prompt.lower()
        assert "feedback" in prompt.lower()
        assert "suggestions" in prompt.lower()

    def test_default_dimensions_is_used_when_none_provided(self) -> None:
        """Test that default dimensions are used when none specified."""
        code = "def test(): pass"
        prompt = get_evaluation_prompt(code=code)

        # Check for all default dimensions
        for dim in DEFAULT_DIMENSION_WEIGHTS:
            # The dimension name should appear in the dimensions section
            assert dim in prompt.lower()

    def test_dimensions_appear_in_order(self) -> None:
        """Test that dimensions appear in the requested order."""
        code = "def test(): pass"
        custom_order = ["performance", "correctness", "style"]
        prompt = get_evaluation_prompt(code=code, dimensions=custom_order)

        # Find positions of dimension headers
        positions = {}
        for dim in custom_order:
            header = f"### {dim.title()}"
            pos = prompt.find(header)
            assert pos != -1, f"Dimension {dim} not found in prompt"
            positions[dim] = pos

        # Verify order
        assert positions["performance"] < positions["correctness"]
        assert positions["correctness"] < positions["style"]
