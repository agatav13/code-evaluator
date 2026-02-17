"""Tests for type definitions (Pydantic models)."""

import math

import pytest
from pydantic import ValidationError

from code_evaluator.types import (
    CodeContext,
    DimensionScore,
    EvaluationConfig,
    EvaluationResult,
)


class TestDimensionScore:
    """Tests for DimensionScore model."""

    def test_create_dimension_score(self) -> None:
        """Test creating a valid dimension score."""
        score = DimensionScore(name="correctness", score=8.5, feedback="Good code")
        assert score.name == "correctness"
        assert score.score == 8.5
        assert score.feedback == "Good code"

    def test_default_feedback(self) -> None:
        """Test default feedback is empty string."""
        score = DimensionScore(name="style", score=7.0)
        assert score.feedback == ""

    def test_score_bounds(self) -> None:
        """Test score must be between 0 and 10."""
        DimensionScore(name="test", score=0.0)
        DimensionScore(name="test", score=10.0)
        DimensionScore(name="test", score=5.5)

        with pytest.raises(ValidationError):
            DimensionScore(name="test", score=-0.1)

        with pytest.raises(ValidationError):
            DimensionScore(name="test", score=10.1)


class TestEvaluationResult:
    """Tests for EvaluationResult model."""

    def test_create_evaluation_result(self) -> None:
        """Test creating a valid evaluation result."""
        dimensions = {"correctness": 8.0, "style": 7.5}
        dimension_details = [
            DimensionScore(name="correctness", score=8.0, feedback="Good"),
            DimensionScore(name="style", score=7.5, feedback="Okay"),
        ]

        result = EvaluationResult(
            score=7.75,
            feedback="Overall good code",
            suggestions=["Improve style"],
            passed=True,
            dimensions=dimensions,
            dimension_details=dimension_details,
        )

        assert result.score == 7.75
        assert result.feedback == "Overall good code"
        assert result.suggestions == ["Improve style"]
        assert result.passed is True
        assert result.dimensions == dimensions
        assert len(result.dimension_details) == 2

    def test_defaults(self) -> None:
        """Test default values for optional fields."""
        result = EvaluationResult(
            score=5.0,
            feedback="Test",
            passed=False,
        )

        assert result.suggestions == []
        assert result.dimensions == {}
        assert result.dimension_details == []
        assert result.raw_response is None

    def test_get_dimension_score(self) -> None:
        """Test getting a specific dimension score."""
        result = EvaluationResult(
            score=7.0,
            feedback="Test",
            passed=True,
            dimensions={"correctness": 8.0, "style": 6.0},
        )

        assert result.get_dimension_score("correctness") == 8.0
        assert result.get_dimension_score("style") == 6.0
        assert result.get_dimension_score("security") is None

    def test_get_lowest_dimensions(self) -> None:
        """Test getting the lowest scoring dimensions."""
        result = EvaluationResult(
            score=7.0,
            feedback="Test",
            passed=True,
            dimensions={
                "correctness": 9.0,
                "style": 5.0,
                "security": 7.0,
                "performance": 4.0,
                "maintainability": 8.0,
            },
        )

        lowest = result.get_lowest_dimensions(3)
        assert len(lowest) == 3
        assert lowest[0] == ("performance", 4.0)
        assert lowest[1] == ("style", 5.0)
        assert lowest[2] == ("security", 7.0)

    def test_get_lowest_dimensions_n_larger_than_available(self) -> None:
        """Test getting lowest dimensions when n > available dimensions."""
        result = EvaluationResult(
            score=7.0,
            feedback="Test",
            passed=True,
            dimensions={"correctness": 8.0, "style": 6.0},
        )

        lowest = result.get_lowest_dimensions(5)
        assert len(lowest) == 2
        assert lowest[0] == ("style", 6.0)
        assert lowest[1] == ("correctness", 8.0)


class TestEvaluationConfig:
    """Tests for EvaluationConfig model."""

    def test_default_config(self) -> None:
        """Test default configuration values."""
        config = EvaluationConfig()

        assert config.threshold == 8.0
        assert config.model == "glm-4.7"
        assert config.api_base is None
        assert config.api_key_env == "ANTHROPIC_AUTH_TOKEN"
        assert config.temperature == 0.3

    def test_custom_config(self) -> None:
        """Test creating custom configuration."""
        config = EvaluationConfig(
            threshold=7.0,
            model="claude-3-5-sonnet-20241022",
            api_base="https://api.example.com",
            temperature=0.5,
        )

        assert config.threshold == 7.0
        assert config.model == "claude-3-5-sonnet-20241022"
        assert config.api_base == "https://api.example.com"
        assert config.temperature == 0.5

    def test_dimension_weights_default(self) -> None:
        """Test default dimension weights sum to 1.0."""
        config = EvaluationConfig()
        total = sum(config.dimension_weights.values())
        assert math.isclose(total, 1.0, rel_tol=1e-2)

    def test_dimension_weights_custom_valid(self) -> None:
        """Test custom dimension weights that sum to 1.0."""
        config = EvaluationConfig(
            dimension_weights={
                "correctness": 0.5,
                "style": 0.2,
                "security": 0.3,
            }
        )
        total = sum(config.dimension_weights.values())
        assert math.isclose(total, 1.0, rel_tol=1e-2)

    def test_dimension_weights_custom_invalid(self) -> None:
        """Test custom dimension weights that don't sum to 1.0."""
        with pytest.raises(ValueError, match="Dimension weights must sum to 1.0"):
            EvaluationConfig(
                dimension_weights={
                    "correctness": 0.5,
                    "style": 0.2,
                    # Missing third dimension, only sums to 0.7
                }
            )

    def test_threshold_bounds(self) -> None:
        """Test threshold must be between 0 and 10."""
        EvaluationConfig(threshold=0.0)
        EvaluationConfig(threshold=10.0)
        EvaluationConfig(threshold=5.5)

        with pytest.raises(ValidationError):
            EvaluationConfig(threshold=-0.1)

        with pytest.raises(ValidationError):
            EvaluationConfig(threshold=10.1)

    def test_temperature_bounds(self) -> None:
        """Test temperature must be between 0 and 1."""
        EvaluationConfig(temperature=0.0)
        EvaluationConfig(temperature=1.0)
        EvaluationConfig(temperature=0.5)

        with pytest.raises(ValidationError):
            EvaluationConfig(temperature=-0.1)

        with pytest.raises(ValidationError):
            EvaluationConfig(temperature=1.1)


class TestCodeContext:
    """Tests for CodeContext model."""

    def test_default_context(self) -> None:
        """Test default context values."""
        context = CodeContext()
        assert context.context == ""
        assert context.language == "python"

    def test_custom_context(self) -> None:
        """Test custom context values."""
        context = CodeContext(
            context="This is a CLI tool",
            language="javascript",
        )
        assert context.context == "This is a CLI tool"
        assert context.language == "javascript"
