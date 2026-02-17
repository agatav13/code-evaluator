"""Tests for the CodeEvaluator class."""

import json
from unittest.mock import MagicMock

import pytest

from code_evaluator.evaluator import CodeEvaluator
from code_evaluator.types import EvaluationConfig


class TestCodeEvaluatorInit:
    """Tests for CodeEvaluator initialization."""

    def test_init_with_default_config(self) -> None:
        """Test initialization with default configuration."""
        evaluator = CodeEvaluator()
        assert evaluator.config.threshold == 8.0
        assert evaluator.config.model == "glm-4.7"

    def test_init_with_custom_config(self) -> None:
        """Test initialization with custom configuration."""
        config = EvaluationConfig(threshold=7.0, model="test-model")
        evaluator = CodeEvaluator(config=config)
        assert evaluator.config.threshold == 7.0
        assert evaluator.config.model == "test-model"

    def test_init_with_custom_client(self) -> None:
        """Test initialization with custom Anthropic client."""
        mock_client = MagicMock()
        evaluator = CodeEvaluator(client=mock_client)
        assert evaluator._client is mock_client


class TestCodeEvaluatorClient:
    """Tests for the client property."""

    def test_client_property_creates_client(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that accessing client property creates a new client."""
        monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "test-key")

        evaluator = CodeEvaluator()
        client = evaluator.client

        assert client is not None
        assert evaluator._client is client
        # Subsequent access returns same instance
        assert evaluator.client is client

    def test_client_property_raises_error_without_api_key(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that accessing client without API key raises ValueError."""
        monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)

        evaluator = CodeEvaluator()

        with pytest.raises(ValueError, match="API key not found"):
            _ = evaluator.client

    def test_client_property_uses_custom_api_base(
        self,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture,
    ) -> None:
        """Test that client uses custom API base from config."""
        monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "test-key")

        config = EvaluationConfig(api_base="https://api.test.com")
        evaluator = CodeEvaluator(config=config)
        _ = evaluator.client

        # The base_url should be passed to Anthropic
        # We can't easily inspect this without mocking Anthropic itself
        assert evaluator._client is not None

    def test_client_property_warns_on_non_https(
        self,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture,
    ) -> None:
        """Test that non-HTTPS API base URL produces a warning."""
        monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "test-key")

        config = EvaluationConfig(api_base="http://api.test.com")
        evaluator = CodeEvaluator(config=config)
        _ = evaluator.client

        captured = capsys.readouterr()
        assert "Warning" in captured.err
        assert "non-HTTPS" in captured.err


class TestCodeEvaluatorEvaluate:
    """Tests for the evaluate method."""

    def test_evaluate_returns_result(
        self,
        mock_client: MagicMock,
        sample_code: str,
        sample_config: EvaluationConfig,
    ) -> None:
        """Test that evaluate returns an EvaluationResult."""
        evaluator = CodeEvaluator(config=sample_config, client=mock_client)
        result = evaluator.evaluate(sample_code)

        assert result.score > 0
        assert isinstance(result.feedback, str)
        assert isinstance(result.passed, bool)
        assert isinstance(result.dimensions, dict)
        assert isinstance(result.suggestions, list)

    def test_evaluate_with_context(
        self,
        mock_client: MagicMock,
        sample_code: str,
    ) -> None:
        """Test evaluation with additional context."""
        evaluator = CodeEvaluator(client=mock_client)
        context = "This is a CLI tool for data processing"
        _ = evaluator.evaluate(sample_code, context=context)

        # The context should be passed to the API call
        mock_client.messages.create.assert_called_once()
        call_args = mock_client.messages.create.call_args
        prompt = call_args.kwargs["messages"][0]["content"]
        assert "CLI tool for data processing" in prompt

    def test_evaluate_with_file_label(
        self,
        mock_client: MagicMock,
        sample_code: str,
        capsys: pytest.CaptureFixture,
    ) -> None:
        """Test evaluation with file label for progress."""
        evaluator = CodeEvaluator(client=mock_client)

        progress_messages = []

        def capture_progress(msg: str) -> None:
            progress_messages.append(msg)

        evaluator.set_progress_callback(capture_progress)
        _ = evaluator.evaluate(sample_code, file_label="test.py")

        assert "test.py" in " ".join(progress_messages)

    def test_evaluate_calculates_weighted_score(
        self,
        sample_code: str,
    ) -> None:
        """Test that evaluate correctly calculates weighted score."""
        # Create a mock response with known scores
        mock_response = MagicMock()
        mock_response.content = [
            MagicMock(
                text=json.dumps(
                    {
                        "correctness": {"score": 8.0, "feedback": "Good"},
                        "style": {"score": 6.0, "feedback": "Okay"},
                        "security": {"score": 10.0, "feedback": "Great"},
                        "performance": {"score": 4.0, "feedback": "Poor"},
                        "maintainability": {"score": 7.0, "feedback": "Good"},
                        "overall_feedback": "Test feedback",
                        "suggestions": ["Improve performance"],
                    }
                )
            )
        ]

        mock_client = MagicMock()
        mock_client.messages.create = MagicMock(return_value=mock_response)

        config = EvaluationConfig(
            threshold=7.0,
            dimension_weights={
                "correctness": 0.30,
                "style": 0.15,
                "security": 0.25,
                "performance": 0.15,
                "maintainability": 0.15,
            },
        )
        evaluator = CodeEvaluator(config=config, client=mock_client)
        result = evaluator.evaluate(sample_code)

        # Calculate expected weighted score
        # 8.0 * 0.30 + 6.0 * 0.15 + 10.0 * 0.25 + 4.0 * 0.15 + 7.0 * 0.15
        # = 2.4 + 0.9 + 2.5 + 0.6 + 1.05 = 7.45
        expected = 7.45
        assert abs(result.score - expected) < 0.01, f"Expected {expected}, got {result.score}"

    def test_evaluate_sets_passed_based_on_threshold(
        self,
        mock_client: MagicMock,
        sample_code: str,
    ) -> None:
        """Test that passed is set correctly based on threshold."""
        # High threshold - should fail
        config = EvaluationConfig(threshold=9.5)
        evaluator = CodeEvaluator(config=config, client=mock_client)
        result = evaluator.evaluate(sample_code)
        assert result.passed is False

        # Low threshold - should pass
        config = EvaluationConfig(threshold=5.0)
        evaluator = CodeEvaluator(config=config, client=mock_client)
        result = evaluator.evaluate(sample_code)
        assert result.passed is True

    def test_evaluate_includes_dimension_details(
        self,
        mock_client: MagicMock,
        sample_code: str,
    ) -> None:
        """Test that evaluation includes dimension details."""
        evaluator = CodeEvaluator(client=mock_client)
        result = evaluator.evaluate(sample_code)

        assert len(result.dimension_details) == 5
        assert all(d.score >= 0 and d.score <= 10 for d in result.dimension_details)
        assert all(isinstance(d.feedback, str) for d in result.dimension_details)

    def test_evaluate_stores_raw_response(
        self,
        mock_client: MagicMock,
        sample_code: str,
    ) -> None:
        """Test that raw response is stored for debugging."""
        evaluator = CodeEvaluator(client=mock_client)
        result = evaluator.evaluate(sample_code)

        assert result.raw_response is not None
        assert len(result.raw_response) > 0


class TestProgressCallback:
    """Tests for progress callback functionality."""

    def test_set_progress_callback(self) -> None:
        """Test setting progress callback."""
        evaluator = CodeEvaluator()
        callback = MagicMock()
        evaluator.set_progress_callback(callback)
        assert evaluator._progress_callback is callback

    def test_set_progress_callback_to_none(self) -> None:
        """Test disabling progress callback."""
        callback = MagicMock()
        evaluator = CodeEvaluator(progress_callback=callback)
        assert evaluator._progress_callback is callback

        evaluator.set_progress_callback(None)
        assert evaluator._progress_callback is None

    def test_emit_progress_calls_callback(self) -> None:
        """Test that emit_progress calls the callback."""
        callback = MagicMock()
        evaluator = CodeEvaluator(progress_callback=callback)
        evaluator._emit_progress("Test message")
        callback.assert_called_once_with("Test message")

    def test_emit_progress_without_callback(self) -> None:
        """Test that emit_progress doesn't crash without callback."""
        evaluator = CodeEvaluator()
        # Should not raise
        evaluator._emit_progress("Test message")


class TestResponseParsing:
    """Tests for LLM response parsing."""

    def test_parse_valid_json_response(
        self,
        mock_client: MagicMock,
        sample_code: str,
    ) -> None:
        """Test parsing a valid JSON response."""
        evaluator = CodeEvaluator(client=mock_client)
        result = evaluator.evaluate(sample_code)
        assert result.score > 0

    def test_parse_json_with_code_blocks(
        self,
        sample_code: str,
    ) -> None:
        """Test parsing JSON wrapped in markdown code blocks."""
        json_response = json.dumps(
            {
                "correctness": {"score": 8.0, "feedback": "Good"},
                "style": {"score": 7.0, "feedback": "Okay"},
                "security": {"score": 9.0, "feedback": "Good"},
                "performance": {"score": 7.5, "feedback": "Good"},
                "maintainability": {"score": 8.0, "feedback": "Good"},
                "overall_feedback": "Test",
                "suggestions": [],
            }
        )

        # Wrap in markdown
        wrapped_response = f"```json\n{json_response}\n```"

        mock_response = MagicMock()
        mock_response.content = [MagicMock(text=wrapped_response)]

        mock_client = MagicMock()
        mock_client.messages.create = MagicMock(return_value=mock_response)

        evaluator = CodeEvaluator(client=mock_client)
        result = evaluator.evaluate(sample_code)
        assert result.score > 0

    def test_parse_response_with_newlines_in_strings(
        self,
        sample_code: str,
    ) -> None:
        """Test parsing JSON with literal newlines in string values."""
        # This is a common issue with LLM-generated JSON
        json_response = """{
    "correctness": {"score": 8.0, "feedback": "Good\nCode has\nmultiple lines"},
    "style": {"score": 7.0, "feedback": "Okay"},
    "security": {"score": 9.0, "feedback": "Good"},
    "performance": {"score": 7.5, "feedback": "Good"},
    "maintainability": {"score": 8.0, "feedback": "Good"},
    "overall_feedback": "Test feedback",
    "suggestions": ["First\nsuggestion", "Second suggestion"]
}"""

        mock_response = MagicMock()
        mock_response.content = [MagicMock(text=json_response)]

        mock_client = MagicMock()
        mock_client.messages.create = MagicMock(return_value=mock_response)

        evaluator = CodeEvaluator(client=mock_client)
        result = evaluator.evaluate(sample_code)
        assert result.score > 0
        # Check that the newline was preserved in one of the dimension_details
        correctness_feedback = next(
            (d.feedback for d in result.dimension_details if d.name == "correctness"), ""
        )
        assert "\n" in correctness_feedback

    def test_fallback_parse_extracts_different_scores(self, sample_code: str) -> None:
        """Test that fallback parsing extracts different scores per dimension."""
        # Create a malformed response that will trigger fallback parsing
        # but still has different scores for each dimension
        malformed_response = """
        Some text before
        "correctness": {"score": 9.0, "feedback": "Great"},
        "style": {"score": 6.0, "feedback": "Needs work"},
        "security": {"score": 8.5, "feedback": "Good"},
        "performance": {"score": 7.0, "feedback": "Okay"},
        "maintainability": {"score": 7.5, "feedback": "Fair"},
        "overall_feedback": "Test",
        "suggestions": []
        """

        mock_response = MagicMock()
        mock_response.content = [MagicMock(text=malformed_response)]

        mock_client = MagicMock()
        mock_client.messages.create = MagicMock(return_value=mock_response)

        evaluator = CodeEvaluator(client=mock_client)
        result = evaluator.evaluate(sample_code)

        # Verify each dimension got a different score
        scores = [d.score for d in result.dimension_details]
        # Should have 5 different scores (approximately)
        unique_scores = set(round(s, 1) for s in scores)
        assert len(unique_scores) > 1, (
            "All dimensions have the same score - fallback parsing failed"
        )
        # Check we got the expected scores
        assert any(abs(s - 9.0) < 0.1 for s in scores), "Missing correctness score 9.0"
        assert any(abs(s - 6.0) < 0.1 for s in scores), "Missing style score 6.0"
