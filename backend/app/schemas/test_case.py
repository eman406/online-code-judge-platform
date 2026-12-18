from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.test_case import TestCaseApprovalStatus, TestCaseSource


class TestCaseCreate(BaseModel):
    __test__ = False

    input_data: str = Field(max_length=100000)
    expected_output: str = Field(max_length=100000)
    is_hidden: bool = True
    points: int = Field(default=10, ge=0, le=1000)
    order_index: int = Field(default=0, ge=0)
    explanation: str | None = Field(default=None, max_length=2000)


class TestCaseUpdate(BaseModel):
    __test__ = False

    input_data: str | None = Field(default=None, max_length=100000)
    expected_output: str | None = Field(default=None, max_length=100000)
    is_hidden: bool | None = None
    points: int | None = Field(default=None, ge=0, le=1000)
    order_index: int | None = Field(default=None, ge=0)
    explanation: str | None = Field(default=None, max_length=2000)


class TestCaseReviewRequest(BaseModel):
    __test__ = False

    approval_status: TestCaseApprovalStatus
    explanation: str | None = Field(default=None, max_length=2000)


class TestCaseSuggestionRequest(BaseModel):
    problem_statement: str = Field(min_length=10, max_length=12000)
    constraints: str | None = Field(default=None, max_length=3000)
    count: int = Field(default=5, ge=1, le=10)

    @field_validator("problem_statement")
    @classmethod
    def validate_problem_statement(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("problem_statement must contain non-whitespace text")
        return value


class TestCaseSuggestionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_data: str
    expected_output: str
    rationale: str


class TestCasePublicResponse(BaseModel):
    """Student-safe schema: only ever returned for approved public test cases."""

    __test__ = False

    id: int
    problem_id: int
    input_data: str
    expected_output: str
    is_hidden: bool
    points: int
    order_index: int
    explanation: str | None

    model_config = {"from_attributes": True}


class TestCaseTeacherResponse(TestCasePublicResponse):
    """Full schema accessible only to problem owner teachers and admins."""

    __test__ = False

    source: TestCaseSource
    approval_status: TestCaseApprovalStatus
    reviewed_by: int | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
