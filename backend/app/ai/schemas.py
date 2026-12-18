import math

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

ALLOWED_RUBRIC_METRICS = frozenset(
    {"correctness", "efficiency", "readability", "edge_cases"}
)


class AIContext(BaseModel):
    """Sanitized AI evaluation context — NEVER includes hidden tests or expected outputs."""

    problem_title: str
    problem_description: str
    constraints: str | None = None
    language: str
    source_code: str
    execution_verdict: str
    passed_test_cases: int
    total_test_cases: int


class TestCaseSuggestion(BaseModel):
    """One unpersisted test-case draft for an instructor to review."""

    __test__ = False
    model_config = ConfigDict(extra="forbid")

    input_data: str = Field(min_length=1, max_length=100000)
    expected_output: str = Field(min_length=1, max_length=100000)
    rationale: str = Field(min_length=1, max_length=1000)

    @field_validator("input_data", "expected_output", "rationale")
    @classmethod
    def require_non_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must contain non-whitespace text")
        return value


class TestCaseSuggestionSet(BaseModel):
    """Validated model output; it is never a persisted TestCase model."""

    __test__ = False
    model_config = ConfigDict(extra="forbid")

    suggestions: list[TestCaseSuggestion] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def reject_duplicate_cases(self) -> "TestCaseSuggestionSet":
        pairs = [
            (item.input_data.strip(), item.expected_output.strip())
            for item in self.suggestions
        ]
        if len(set(pairs)) != len(pairs):
            raise ValueError("suggestions must not contain duplicate cases")
        return self


class AIEvaluationPayload(BaseModel):
    overall_score: float = Field(ge=0.0, le=100.0)
    rubric_scores: dict[str, float] = Field(default_factory=dict)
    feedback_summary: str = Field(min_length=1, max_length=4000)
    strengths: list[str] = Field(default_factory=list, max_length=20)
    improvements: list[str] = Field(default_factory=list, max_length=20)
    suspicious_patterns: list[str] = Field(default_factory=list, max_length=20)
    is_hardcoded_suspected: bool = False
    provider_name: str = "heuristic_fallback"
    model_name: str = "static-heuristic-v1"

    @field_validator("overall_score")
    @classmethod
    def validate_overall_score(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("overall_score must be a finite number")
        return value

    @field_validator("rubric_scores")
    @classmethod
    def validate_rubric_scores(cls, value: dict[str, float]) -> dict[str, float]:
        for metric, score in value.items():
            if metric not in ALLOWED_RUBRIC_METRICS:
                raise ValueError(
                    f"Unsupported rubric metric '{metric}'; allowed: {sorted(ALLOWED_RUBRIC_METRICS)}"
                )
            numeric_score = float(score)
            if not math.isfinite(numeric_score) or not (0.0 <= numeric_score <= 100.0):
                raise ValueError(
                    f"Rubric score for '{metric}' must be finite and between 0 and 100"
                )
        return value
