from pydantic import BaseModel

from app.schemas.submission import SubmissionSummaryResponse


class StudentDashboardResponse(BaseModel):
    total_published_problems: int
    attempted_problems: int
    solved_problems: int
    total_submissions: int
    accepted_submissions: int
    pending_submissions: int
    average_score: float
    recent_submissions: list[SubmissionSummaryResponse]


class TeacherDashboardResponse(BaseModel):
    total_problems: int
    published_problems: int
    draft_problems: int
    total_submissions: int
    accepted_submissions: int
    pending_submissions: int
    unreleased_submissions: int
    pending_test_case_approvals: int
    recent_submissions: list[SubmissionSummaryResponse]


class ExecutionQueueStatus(BaseModel):
    connected: bool
    queue_name: str
    queue_length: int | None
    execution_provider: str
    execution_provider_healthy: bool


class AdminDashboardResponse(BaseModel):
    total_users: int
    active_users: int
    verified_users: int
    admin_count: int
    teacher_count: int
    student_count: int
    total_problems: int
    published_problems: int
    total_submissions: int
    accepted_submissions: int
    pending_submissions: int
    failed_submissions: int
    execution_queue: ExecutionQueueStatus
