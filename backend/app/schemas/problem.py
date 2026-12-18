import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.problem import ProblemDifficulty, ScoringMode
from app.models.submission import ProgrammingLanguage
from app.schemas.test_case import TestCasePublicResponse

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_VALID_LANGUAGE_KEYS = {lang.value for lang in ProgrammingLanguage}


def _deduplicate_languages(
    value: list[ProgrammingLanguage],
) -> list[ProgrammingLanguage]:
    seen: list[ProgrammingLanguage] = []
    for lang in value:
        if lang not in seen:
            seen.append(lang)
    return seen


def _validate_language_code_map(value: dict[str, str]) -> dict[str, str]:
    invalid = [key for key in value if key not in _VALID_LANGUAGE_KEYS]
    if invalid:
        raise ValueError(
            f"Unsupported language key(s): {', '.join(sorted(invalid))}"
        )
    return value


class ProblemExample(BaseModel):
    input: str = Field(max_length=10000)
    output: str = Field(max_length=10000)
    explanation: str | None = Field(default=None, max_length=2000)


class ProblemBase(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    slug: str | None = Field(default=None, min_length=3, max_length=220)
    description: str = Field(min_length=10)
    difficulty: ProblemDifficulty = ProblemDifficulty.MEDIUM
    constraints: str | None = None
    input_format: str | None = None
    output_format: str | None = None
    examples: list[ProblemExample] = Field(default_factory=list, max_length=20)
    time_limit_ms: int = Field(default=2000, ge=100, le=30000)
    memory_limit_kb: int = Field(default=262144, ge=16384, le=1048576)
    output_limit_kb: int = Field(default=1024, ge=16, le=16384)
    max_score: int = Field(default=100, ge=1, le=1000)
    scoring_mode: ScoringMode = ScoringMode.PARTIAL
    execution_weight: float = Field(default=1.0, ge=0.0, le=10.0)
    ai_weight: float = Field(default=0.0, ge=0.0, le=10.0)
    auto_release_results: bool = True
    supported_languages: list[ProgrammingLanguage] = Field(
        default_factory=lambda: [
            ProgrammingLanguage.PYTHON,
            ProgrammingLanguage.CPP,
            ProgrammingLanguage.JAVA,
            ProgrammingLanguage.JAVASCRIPT,
        ],
        min_length=1,
    )
    starter_code: dict[str, str] = Field(default_factory=dict)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if not _SLUG_RE.match(cleaned):
            raise ValueError(
                "Slug must contain lowercase letters, digits, and single hyphens"
            )
        return cleaned

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        if len(value.strip()) < 10:
            raise ValueError("Description must contain at least 10 non-whitespace characters")
        return value

    @field_validator("supported_languages")
    @classmethod
    def deduplicate_languages(
        cls, value: list[ProgrammingLanguage]
    ) -> list[ProgrammingLanguage]:
        return _deduplicate_languages(value)

    @field_validator("starter_code")
    @classmethod
    def validate_starter_code(cls, value: dict[str, str]) -> dict[str, str]:
        return _validate_language_code_map(value)

    @model_validator(mode="after")
    def validate_weights(self) -> "ProblemBase":
        if (self.execution_weight + self.ai_weight) <= 0:
            raise ValueError("execution_weight + ai_weight must be greater than 0")
        return self


class ProblemCreate(ProblemBase):
    is_published: bool = False
    reference_solutions: dict[str, str] = Field(default_factory=dict)

    @field_validator("reference_solutions")
    @classmethod
    def validate_reference_solutions(cls, value: dict[str, str]) -> dict[str, str]:
        return _validate_language_code_map(value)


class ProblemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=10)
    difficulty: ProblemDifficulty | None = None
    constraints: str | None = None
    input_format: str | None = None
    output_format: str | None = None
    examples: list[ProblemExample] | None = Field(default=None, max_length=20)
    time_limit_ms: int | None = Field(default=None, ge=100, le=30000)
    memory_limit_kb: int | None = Field(default=None, ge=16384, le=1048576)
    output_limit_kb: int | None = Field(default=None, ge=16, le=16384)
    max_score: int | None = Field(default=None, ge=1, le=1000)
    scoring_mode: ScoringMode | None = None
    execution_weight: float | None = Field(default=None, ge=0.0, le=10.0)
    ai_weight: float | None = Field(default=None, ge=0.0, le=10.0)
    auto_release_results: bool | None = None
    supported_languages: list[ProgrammingLanguage] | None = Field(
        default=None, min_length=1
    )
    starter_code: dict[str, str] | None = None
    reference_solutions: dict[str, str] | None = None

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is not None and len(value.strip()) < 10:
            raise ValueError("Description must contain at least 10 non-whitespace characters")
        return value

    @field_validator("supported_languages")
    @classmethod
    def deduplicate_languages(
        cls, value: list[ProgrammingLanguage] | None
    ) -> list[ProgrammingLanguage] | None:
        if value is None:
            return None
        return _deduplicate_languages(value)

    @field_validator("starter_code", "reference_solutions")
    @classmethod
    def validate_language_maps(
        cls, value: dict[str, str] | None
    ) -> dict[str, str] | None:
        if value is None:
            return None
        return _validate_language_code_map(value)


class ProblemSummaryResponse(BaseModel):
    id: int
    title: str
    slug: str
    difficulty: ProblemDifficulty
    time_limit_ms: int
    memory_limit_kb: int
    max_score: int
    scoring_mode: ScoringMode
    supported_languages: list[str]
    is_published: bool
    created_by: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PaginatedProblemsResponse(BaseModel):
    items: list[ProblemSummaryResponse]
    total: int
    skip: int
    limit: int


class ProblemStudentDetailResponse(ProblemSummaryResponse):
    description: str
    constraints: str | None
    input_format: str | None
    output_format: str | None
    examples: list[ProblemExample]
    output_limit_kb: int
    execution_weight: float
    ai_weight: float
    auto_release_results: bool
    starter_code: dict[str, str]
    public_test_cases: list[TestCasePublicResponse] = Field(default_factory=list)


class ProblemTeacherDetailResponse(ProblemStudentDetailResponse):
    reference_solutions: dict[str, str] = Field(default_factory=dict)
    total_test_cases: int = 0
    hidden_test_cases_count: int = 0
