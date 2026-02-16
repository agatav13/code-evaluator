"""Core code evaluation logic."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, cast

import dotenv
from anthropic import Anthropic

from code_evaluator.criteria import (
    DEFAULT_DIMENSION_WEIGHTS,
    SYSTEM_PROMPTS,
    get_evaluation_prompt,
    get_refinement_prompt,
)
from code_evaluator.types import (
    DimensionScore,
    EvaluationConfig,
    EvaluationResult,
    IterationHistory,
    ProgressCallback,
    RefinementResult,
)

# Load .env file from project root
_project_root = Path(__file__).parent.parent.parent
dotenv.load_dotenv(_project_root / ".env")


class CodeEvaluator:
    """Main class for evaluating and refining code."""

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
            max_tokens=8192,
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
            response = response[start:end].strip()
        elif "```" in response:
            start = response.find("```") + 3
            end = response.find("```", start)
            response = response[start:end].strip()

        try:
            return json.loads(response)
        except json.JSONDecodeError as e:
            # Try to fix common LLM JSON issues: unescaped newlines in strings
            try:
                fixed = self._fix_json_newlines(response)
                return json.loads(fixed)
            except Exception:
                pass

            # Print the raw response for debugging
            import sys

            print(f"[DEBUG] JSON parsing failed: {e}", file=sys.stderr)
            print("[DEBUG] Raw response preview (first 500 chars):", file=sys.stderr)
            print(original_response[:500], file=sys.stderr)
            # Fallback: try to parse scores manually
            result: dict[str, Any] = {
                "overall_feedback": f"Failed to parse response properly: {e}",
                "suggestions": [],
            }
            for dim in dimensions:
                result[dim] = {"score": 5.0, "feedback": "Could not parse feedback"}
            return result

    def _fix_json_newlines(self, json_str: str) -> str:
        """Fix unescaped newlines in JSON string values.

        LLMs often generate JSON with literal newlines in string values.
        This attempts to fix that by finding string values and escaping newlines.

        Args:
            json_str: Potentially malformed JSON string

        Returns:
            Fixed JSON string
        """
        result = []
        i = 0
        in_string = False

        while i < len(json_str):
            char = json_str[i]

            # Check for unescaped quote (start or end of string)
            if char == '"':
                # Check if it's escaped
                is_escaped = False
                j = i - 1
                while j >= 0 and json_str[j] == "\\":
                    is_escaped = not is_escaped
                    j -= 1

                if not is_escaped:
                    in_string = not in_string
                result.append(char)

            elif in_string:
                # Inside a string value
                if char == "\n":
                    result.append("\\n")
                elif char == "\t":
                    result.append("\\t")
                elif char == "\r":
                    # Skip carriage returns
                    pass
                else:
                    result.append(char)
            else:
                result.append(char)

            i += 1

        return "".join(result)

    def refine(
        self,
        initial_code: str,
        context: str = "",
        max_iterations: int | None = None,
        file_label: str = "",
    ) -> RefinementResult:
        """Iteratively refine code until it meets the threshold or max iterations.

        Args:
            initial_code: Starting code to improve
            context: Additional context about the code
            max_iterations: Maximum refinement iterations
            file_label: Optional label for the file being refined (for progress)

        Returns:
            RefinementResult with final code and history
        """
        if max_iterations is None:
            max_iterations = self.config.max_iterations

        current_code = initial_code
        history: list[IterationHistory] = []
        converged = False

        label_msg = f" {file_label}" if file_label else ""
        self._emit_progress(f"Starting refinement{label_msg} (max {max_iterations} iterations)...")

        for iteration in range(1, max_iterations + 1):
            self._emit_progress(f"Iteration {iteration}/{max_iterations}{label_msg}...")

            # Evaluate current code
            result = self.evaluate(code=current_code, context=context, file_label=file_label)

            # Record this iteration
            history.append(
                IterationHistory(
                    iteration=iteration,
                    score=result.score,
                    code=current_code,
                    feedback=result.feedback,
                    timestamp=datetime.now().isoformat(),
                )
            )

            # Check if we've met the threshold
            if result.passed:
                self._emit_progress(f"✓ Passed threshold (score: {result.score:.1f}){label_msg}")
                converged = True
                break

            self._emit_progress(f"Score: {result.score:.1f} - generating improved code...")

            # Generate improved code
            feedback_summary = self._build_feedback_summary(result)
            current_code = self._generate_improved_code(
                code=current_code,
                feedback=feedback_summary,
                context=context,
                file_label=file_label,
            )

        if not converged:
            self._emit_progress(f"Reached max iterations without passing threshold{label_msg}")

        return RefinementResult(
            final_code=current_code,
            initial_score=history[0].score if history else 0.0,
            final_score=history[-1].score if history else 0.0,
            iterations=len(history),
            history=history,
            converged=converged,
            feedback=self._build_refinement_summary(history),
        )

    def _build_feedback_summary(self, result: EvaluationResult) -> str:
        """Build a feedback summary for refinement.

        Args:
            result: Evaluation result

        Returns:
            Formatted feedback string
        """
        parts = [f"**Overall Score:** {result.score}/10.0"]

        for dim_detail in result.dimension_details:
            if dim_detail.score < 8.0:  # Only include dimensions needing improvement
                parts.append(
                    f"\n**{dim_detail.name.title()}** ({dim_detail.score}/10): "
                    f"{dim_detail.feedback}"
                )

        if result.suggestions:
            parts.append("\n**Suggestions:**")
            for i, suggestion in enumerate(result.suggestions, 1):
                parts.append(f"  {i}. {suggestion}")

        return "\n".join(parts)

    def _build_refinement_summary(self, history: list[IterationHistory]) -> str:
        """Build a summary of the refinement process.

        Args:
            history: Iteration history

        Returns:
            Summary string
        """
        if not history:
            return "No iterations performed."

        initial = history[0]
        final = history[-1]

        improvement = final.score - initial.score
        direction = (
            "improved" if improvement > 0 else "degraded" if improvement < 0 else "stayed the same"
        )

        return (
            f"Code {direction} from {initial.score:.2f} to {final.score:.2f} "
            f"({abs(improvement):.2f} points) over {len(history)} iteration(s)."
        )

    def _generate_improved_code(
        self,
        code: str,
        feedback: str,
        context: str = "",
        file_label: str = "",
    ) -> str:
        """Generate an improved version of code based on feedback.

        Args:
            code: Current code
            feedback: Feedback to address
            context: Additional context about the code
            file_label: Optional label for the file being refined (for progress)

        Returns:
            Improved code
        """
        prompt = get_refinement_prompt(
            code=code,
            feedback=feedback,
            context=context,
        )

        label_msg = f" {file_label}" if file_label else ""
        self._emit_progress(f"Calling LLM for code improvement{label_msg}...")
        response = self.client.messages.create(
            model=self.config.model,
            max_tokens=8192,
            temperature=self.config.temperature,
            system=SYSTEM_PROMPTS["refinement"],
            messages=[{"role": "user", "content": prompt}],
        )

        # Extract text from the response content blocks
        raw_response = ""
        for block in response.content:
            if hasattr(block, "text"):
                raw_response = block.text
                break

        if not raw_response:
            raise ValueError("No text content found in response")

        return self._parse_refinement_response(cast(str, raw_response), code)

    def _parse_refinement_response(self, response: str, fallback_code: str) -> str:
        """Parse the refinement response to extract improved code.

        Args:
            response: Raw LLM response
            fallback_code: Code to return if parsing fails

        Returns:
            Improved code or fallback
        """
        response = response.strip()

        # Try JSON format first
        if "```json" in response:
            start = response.find("```json") + 7
            end = response.find("```", start)
            json_str = response[start:end].strip()
            try:
                data = json.loads(json_str)
                return data.get("improved_code", fallback_code)
            except json.JSONDecodeError:
                pass
        elif "```" in response:
            # Try to extract code from markdown block
            start = response.find("```") + 3
            end = response.find("```", start)
            code_block = response[start:end].strip()

            # Remove language identifier if present
            if code_block.startswith("python") or code_block.startswith("Python"):
                lines = code_block.split("\n", 1)
                code_block = lines[1] if len(lines) > 1 else code_block

            return code_block

        # Last resort: try to parse JSON from the whole response
        try:
            data = json.loads(response)
            return data.get("improved_code", fallback_code)
        except json.JSONDecodeError:
            return fallback_code
