import math
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.core.config import settings
from app.models.ai_evaluation import AIEvaluationStatus
from app.models.submission import (
    ProgrammingLanguage,
    SubmissionStatus,
    SubmissionVerdict,
)


class LanguageResponse(BaseModel):
    id: str
    display_name: str
    file_extension: str
    judge0_language_id: int
    is_compiled: bool
    default_starter_code: str


def _validate_source_code(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Source code cannot contain null bytes")
    if not value.strip():
        raise ValueError("Source code cannot be empty")
    if len(value.encode("utf-8")) > settings.MAX_SUBMISSION_CODE_BYTES:
        raise ValueError(
            f"Source code exceeds maximum allowed size of {settings.MAX_SUBMISSION_CODE_BYTES} bytes"
        )
    return value


class SubmissionCreate(BaseModel):
    problem_id: int = Field(ge=1)
    language: ProgrammingLanguage
    source_code: str = Field(min_length=1)

    @field_validator("source_code")
    @classmethod
    def validate_source_code(cls, value: str) -> str:
        return _validate_source_code(value)


class SubmissionTestResultStudentResponse(BaseModel):
    id: int
    submission_id: int
    test_case_id: int | None
    passed: bool
    verdict: str
    execution_time_ms: int | None
    memory_used_kb: int | None
    is_hidden: bool
    actual_output: str | None = None
    error_output: str | None = None


class SubmissionTestResultTeacherResponse(SubmissionTestResultStudentResponse):
    pass


class AIEvaluationResponse(BaseModel):
    id: int
    submission_id: int
    model_name: str
    provider_name: str
    prompt_version: str
    status: AIEvaluationStatus
    overall_score: float | None
    rubric_scores: dict[str, float]
    feedback_summary: str | None
    strengths: list[str]
    improvements: list[str]
    suspicious_patterns: list[str]
    is_hardcoded_suspected: bool
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SubmissionSummaryResponse(BaseModel):
    id: int
    user_id: int
    problem_id: int
    language: ProgrammingLanguage
    status: SubmissionStatus
    verdict: SubmissionVerdict | None
    score: float | None
    max_score: float
    passed_test_cases: int | None
    total_test_cases: int | None
    execution_time_ms: int | None
    memory_used_kb: int | None
    is_released: bool
    results_pending_release: bool = False
    created_at: datetime
    completed_at: datetime | None


class SubmissionCreateResponse(SubmissionSummaryResponse):
    queue_dispatched: bool


class PaginatedSubmissionsResponse(BaseModel):
    items: list[SubmissionSummaryResponse]
    total: int
    skip: int
    limit: int


class SubmissionStudentDetailResponse(SubmissionSummaryResponse):
    source_code: str
    execution_score: float | None
    ai_score: float | None
    override_score: float | None
    compile_output: str | None
    error_message: str | None
    test_results: list[SubmissionTestResultStudentResponse] = Field(default_factory=list)
    ai_evaluation: AIEvaluationResponse | None = None


class SubmissionTeacherDetailResponse(SubmissionStudentDetailResponse):
    override_reason: str | None
    overridden_by: int | None
    overridden_at: datetime | None
    released_at: datetime | None
    released_by: int | None
    test_results: list[SubmissionTestResultTeacherResponse] = Field(default_factory=list)


class ScoreOverrideRequest(BaseModel):
    override_score: float = Field(ge=0.0)
    override_reason: str = Field(min_length=3, max_length=1000)

    @field_validator("override_score")
    @classmethod
    def validate_finite_override(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("override_score must be a finite number")
        return value


class ReleaseControlRequest(BaseModel):
    is_released: bool


class SampleRunRequest(BaseModel):
    language: ProgrammingLanguage
    source_code: str = Field(min_length=1)

    @field_validator("source_code")
    @classmethod
    def validate_source_code(cls, value: str) -> str:
        return _validate_source_code(value)


class SampleRunCaseResult(BaseModel):
    test_case_id: int
    passed: bool
    verdict: SubmissionVerdict
    input_data: str
    expected_output: str
    actual_output: str | None = None
    error_output: str | None = None
    execution_time_ms: int | None = None
    memory_used_kb: int | None = None


class SampleRunResponse(BaseModel):
    problem_id: int
    language: ProgrammingLanguage
    verdict: SubmissionVerdict
    passed_test_cases: int
    total_test_cases: int
    compile_output: str | None = None
    results: list[SampleRunCaseResult] = Field(default_factory=list)
