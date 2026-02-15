"""Type definitions for code evaluation results."""

# Any is used for model_post_init which is part of Pydantic's API
from typing import Any  # noqa: ANN401

from pydantic import BaseModel, Field


class DimensionScore(BaseModel):
    """Score for a specific evaluation dimension."""

    name: str = Field(description="Name of the dimension (e.g., 'correctness', 'security')")
    score: float = Field(ge=0.0, le=10.0, description="Score from 0 to 10")
    feedback: str = Field(default="", description="Specific feedback for this dimension")


class EvaluationResult(BaseModel):
    """Result of a code evaluation."""

    score: float = Field(ge=0.0, le=10.0, description="Overall score from 0 to 10")
    feedback: str = Field(description="General feedback on the code")
    suggestions: list[str] = Field(
        default_factory=list,
        description="List of improvement suggestions",
    )
    passed: bool = Field(description="Whether the code meets the threshold")
    dimensions: dict[str, float] = Field(
        default_factory=dict,
        description="Scores per dimension (name -> score)"
    )
    dimension_details: list[DimensionScore] = Field(
        default_factory=list,
        description="Detailed scores and feedback per dimension"
    )
    raw_response: str | None = Field(default=None, description="Raw LLM response for debugging")

    def get_dimension_score(self, dimension: str) -> float | None:
        """Get the score for a specific dimension."""
        return self.dimensions.get(dimension)

    def get_lowest_dimensions(self, n: int = 3) -> list[tuple[str, float]]:
        """Get the n lowest-scoring dimensions."""
        sorted_dims = sorted(self.dimensions.items(), key=lambda x: x[1])
        return sorted_dims[:n]


class IterationHistory(BaseModel):
    """Record of a single iteration in the refinement process."""

    iteration: int = Field(ge=1, description="Iteration number (1-indexed)")
    score: float = Field(ge=0.0, le=10.0, description="Score for this iteration")
    code: str = Field(description="Code at this iteration")
    feedback: str = Field(description="Feedback received")
    timestamp: str = Field(default="", description="When this iteration occurred")


class RefinementResult(BaseModel):
    """Result of an iterative refinement process."""

    final_code: str = Field(description="The improved code after refinement")
    initial_score: float = Field(description="Starting score")
    final_score: float = Field(description="Final score after refinement")
    iterations: int = Field(description="Number of iterations performed")
    history: list[IterationHistory] = Field(
        default_factory=list,
        description="Full history of all iterations"
    )
    converged: bool = Field(description="Whether refinement converged to threshold")
    feedback: str = Field(description="Summary of the refinement process")


class EvaluationConfig(BaseModel):
    """Configuration for code evaluation."""

    threshold: float = Field(default=7.0, ge=0.0, le=10.0, description="Passing threshold score")
    model: str = Field(default="glm-4.7", description="Model to use for evaluation")
    api_base: str | None = Field(
        default=None, description="Custom API base URL"
    )
    api_key_env: str = Field(
        default="ANTHROPIC_AUTH_TOKEN",
        description="Environment variable for API key",
    )
    max_iterations: int = Field(
        default=5, ge=1, description="Maximum iterations for refinement"
    )
    temperature: float = Field(
        default=0.3, ge=0.0, le=1.0, description="Temperature for generation"
    )

    # Dimension weights
    dimension_weights: dict[str, float] = Field(
        default_factory=lambda: {
            "correctness": 0.30,
            "style": 0.15,
            "security": 0.25,
            "performance": 0.15,
            "maintainability": 0.15,
        },
        description="Weight for each dimension (must sum to 1.0)"
    )

    def model_post_init(self, __context: Any) -> None:  # noqa: ANN401
        """Validate dimension weights sum to 1.0."""
        total = sum(self.dimension_weights.values())
        if not (0.99 <= total <= 1.01):  # Allow small floating point errors
            raise ValueError(f"Dimension weights must sum to 1.0, got {total}")


class CodeContext(BaseModel):
    """Context information for code evaluation."""

    requirements: str = Field(default="", description="What the code should do")
    context: str = Field(default="", description="Additional context about the code")
    constraints: list[str] = Field(
        default_factory=list,
        description="Specific constraints or requirements",
    )
    language: str = Field(default="python", description="Programming language")
