"""Core code evaluation logic."""

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, cast

import dotenv
from anthropic import Anthropic

from code_evaluator.criteria import (
    DEFAULT_DIMENSION_WEIGHTS,
    SYSTEM_PROMPTS,
    get_evaluation_prompt,
)
from code_evaluator.types import (
    DimensionScore,
    EvaluationConfig,
    EvaluationResult,
    ProgressCallback,
)


# Load .env file from project root
def _load_env_file() -> None:
    """Load .env file from project root.

    This function is called at module import time to load environment variables.
    """
    _project_root = Path(__file__).parent.parent.parent
    dotenv.load_dotenv(_project_root / ".env")


_load_env_file()


# Pre-compiled regex patterns for fallback parsing
_SCORE_PATTERN = re.compile(r'"(?P<dim>[^"]+)"\s*:\s*{\s*"score"\s*:\s*(?P<score>[\d.]+)')

# Pattern to find score for a specific dimension
_DIM_SCORE_PATTERN = r'"{dim}"\s*:\s*{{\s*"score"\s*:\s*(?P<score>[\d.]+)'


class CodeEvaluator:
    """Main class for evaluating code."""

    def __init__(
        self,
        config: EvaluationConfig | None = None,
        client: Anthropic | None = None,
        progress_callback: ProgressCallback | None = None,
    ) -> None:
        """Initialize the code evaluator.

        Args:
            config: Evaluation configuration
            client: Anthropic client (created from config if not provided)
            progress_callback: Optional callback for progress updates
        """
        self.config = config or EvaluationConfig()
        self._client = client
        self._system_prompt = SYSTEM_PROMPTS["evaluation"]
        self._progress_callback = progress_callback

    def _emit_progress(self, message: str) -> None:
        """Emit a progress update if a callback is registered.

        Args:
            message: Progress message to emit
        """
        if self._progress_callback:
            self._progress_callback(message)

    def set_progress_callback(self, callback: ProgressCallback | None) -> None:
        """Set or update the progress callback.

        Args:
            callback: New callback function, or None to disable
        """
        self._progress_callback = callback

    @property
    def client(self) -> Anthropic:
        """Get or create the API client."""
        if self._client is None:
            api_key = os.getenv(self.config.api_key_env)
            if not api_key:
                raise ValueError(
                    f"API key not found. Set {self.config.api_key_env} environment variable."
                )

            client_kwargs: dict[str, Any] = {"api_key": api_key}
            if self.config.api_base:
                # Warn if using non-HTTPS URL for potential security risk
                if not self.config.api_base.startswith("https://"):
                    sys.stderr.write(
                        f"Warning: Using non-HTTPS API base URL: {self.config.api_base}\n"
                    )
                client_kwargs["base_url"] = self.config.api_base

            self._client = Anthropic(**client_kwargs)

        return self._client

    def evaluate(
        self,
        code: str,
        context: str = "",
        file_label: str = "",
    ) -> EvaluationResult:
        """Evaluate a piece of code.

        Args:
            code: The code to evaluate
            context: Additional context about the code
            file_label: Optional label for the file being evaluated (for progress)

        Returns:
            EvaluationResult with scores and feedback
        """
        dimensions = list(DEFAULT_DIMENSION_WEIGHTS.keys())

        # Build the prompt
        prompt = get_evaluation_prompt(
            code=code,
            context=context,
            language="python",
            dimensions=dimensions,
        )

        # Call the LLM
        label_msg = f" {file_label}" if file_label else ""
        self._emit_progress(f"Calling LLM for evaluation{label_msg}...")
        response = self.client.messages.create(
            model=self.config.model,
            max_tokens=16384,
            temperature=self.config.temperature,
            system=self._system_prompt,
            messages=[{"role": "user", "content": prompt}],
        )

        self._emit_progress("Parsing evaluation response...")

        # Extract text from the response content blocks
        raw_response = ""
        for block in response.content:
            if hasattr(block, "text"):
                raw_response = block.text
                break

        if not raw_response:
            raise ValueError("No text content found in response")

        parsed = self._parse_evaluation_response(cast(str, raw_response), dimensions)

        # Calculate weighted overall score
        weights = self.config.dimension_weights
        overall_score = sum(
            parsed.get(dim, {}).get("score", 0.0) * weights.get(dim, 0.0) for dim in dimensions
        )

        # Build dimension scores
        dimension_details = []
        dimension_scores = {}
        for dim in dimensions:
            dim_data = parsed.get(dim, {})
            score = dim_data.get("score", 0.0)
            feedback = dim_data.get("feedback", "")
            dimension_details.append(DimensionScore(name=dim, score=score, feedback=feedback))
            dimension_scores[dim] = score

        return EvaluationResult(
            score=round(overall_score, 2),
            feedback=parsed.get("overall_feedback", ""),
            suggestions=parsed.get("suggestions", []),
            passed=overall_score >= self.config.threshold,
            dimensions=dimension_scores,
            dimension_details=dimension_details,
            raw_response=cast(str, raw_response),
        )

    def _parse_evaluation_response(self, response: str, dimensions: list[str]) -> dict[str, Any]:
        """Parse the LLM response into structured data.

        Args:
            response: Raw LLM response text
            dimensions: Expected dimension names

        Returns:
            Parsed dictionary with scores and feedback
        """
        # Try to extract JSON from response
        original_response = response
        response = response.strip()

        # Look for JSON block markers
        if "```json" in response:
            start = response.find("```json") + 7
            end = response.find("```", start)
            if end > start:
                response = response[start:end].strip()
        elif "```" in response:
            start = response.find("```") + 3
            end = response.find("```", start)
            if end > start:
                response = response[start:end].strip()

        # Try multiple parsing strategies
        parsing_attempts = [
            ("Direct parse", lambda: json.loads(response)),
            ("Fix newlines then parse", lambda: json.loads(self._fix_json_newlines(response))),
            ("Try parsing from { to last }", lambda: self._extract_partial_json(response)),
        ]

        last_error = None
        for attempt_name, attempt_func in parsing_attempts:
            try:
                return attempt_func()
            except Exception as e:
                last_error = e
                continue

        # All attempts failed - print debug info and return fallback
        print("[DEBUG] JSON parsing failed after all attempts", file=sys.stderr)
        print(f"[DEBUG] Last error: {last_error}", file=sys.stderr)
        print("[DEBUG] Raw response preview (first 500 chars):", file=sys.stderr)
        print(original_response[:500], file=sys.stderr)

        # Fallback: try to parse scores manually using regex
        result = self._fallback_parse(original_response, dimensions)
        return result

    def _extract_partial_json(self, response: str) -> dict[str, Any]:
        """Try to extract a complete JSON object from a potentially truncated response.

        Args:
            response: Potentially truncated JSON string

        Returns:
            Parsed dictionary
        """
        # Find the first { and last }
        start = response.find("{")
        end = response.rfind("}")

        if start != -1 and end != -1 and end > start:
            partial = response[start : end + 1]
            fixed = self._fix_json_newlines(partial)
            return json.loads(fixed)

        raise ValueError("Could not find valid JSON boundaries")

    def _fallback_parse(self, response: str, dimensions: list[str]) -> dict[str, Any]:
        """Fallback parsing using regex to extract scores.

        Args:
            response: Raw response text
            dimensions: Expected dimension names

        Returns:
            Parsed dictionary with extracted data
        """
        result: dict[str, Any] = {
            "overall_feedback": "Response parsing failed, using fallback extraction",
            "suggestions": [],
        }

        # Try to extract scores for each specific dimension
        for dim in dimensions:
            # Build pattern to find score for this specific dimension
            pattern = re.compile(_DIM_SCORE_PATTERN.format(dim=dim))
            match = pattern.search(response)
            if match:
                score = float(match.group("score"))
                result[dim] = {"score": score, "feedback": "Extracted via fallback"}
            else:
                result[dim] = {"score": 5.0, "feedback": "Could not extract score"}

        return result

    def _fix_json_newlines(self, json_str: str) -> str:
        """Fix unescaped newlines in JSON string values.

        LLMs often generate JSON with literal newlines in string values.
        This attempts to fix that using multiple strategies.

        Args:
            json_str: Potentially malformed JSON string

        Returns:
            Fixed JSON string
        """
        # Character-by-character approach (most robust)
        result_parts = []
        i = 0
        in_string = False
        escape_next = False

        while i < len(json_str):
            char = json_str[i]

            if escape_next:
                # Previous char was backslash, this char is escaped
                result_parts.append(char)
                escape_next = False
            elif char == "\\":
                # Start of escape sequence
                result_parts.append(char)
                escape_next = True
            elif char == '"':
                # Toggle string state
                in_string = not in_string
                result_parts.append(char)
            elif in_string:
                # Inside a string value - escape special characters
                if char == "\n":
                    result_parts.append("\\n")
                elif char == "\t":
                    result_parts.append("\\t")
                elif char == "\r":
                    # Skip carriage returns entirely
                    pass
                else:
                    result_parts.append(char)
            else:
                # Outside strings - keep as is
                result_parts.append(char)

            i += 1

        fixed = "".join(result_parts)

        # Strategy 2: Try to fix truncated JSON by closing open structures
        if not fixed.endswith("}"):
            # Count open vs close braces and try to close them
            open_braces = fixed.count("{") - fixed.count("}")
            open_brackets = fixed.count("[") - fixed.count("]")

            # Remove trailing incomplete string
            last_quote = fixed.rfind('": "')
            if last_quote != -1:
                # Find where the value starts (after the quote and space)
                value_start = last_quote + 4
                # Check if there's an unclosed string
                trailing = fixed[value_start:]
                if '"' not in trailing:
                    # String is unclosed, close it
                    fixed = fixed[:value_start] + '"}'

            # Add closing braces/brackets
            for _ in range(open_brackets):
                if not fixed.endswith("]"):
                    fixed += "]"
            for _ in range(open_braces):
                if not fixed.endswith("}"):
                    fixed += "}"

        return fixed
