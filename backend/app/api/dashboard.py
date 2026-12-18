from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.api.submissions import _to_summary
from app.db.session import get_db
from app.models import (
    Problem,
    Submission,
    SubmissionStatus,
    SubmissionVerdict,
    TestCase,
    TestCaseApprovalStatus,
    User,
    UserRole,
)
from app.schemas.dashboard import (
    AdminDashboardResponse,
    ExecutionQueueStatus,
    StudentDashboardResponse,
    TeacherDashboardResponse,
)
from app.services.execution import get_execution_provider
from app.services.queue_service import queue_client

router = APIRouter(prefix="/dashboard", tags=["Dashboards"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
TeacherOrAdmin = Annotated[
    User, Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))
]
AdminOnly = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


@router.get("/student", response_model=StudentDashboardResponse)
def get_student_dashboard(
    db: DbSession,
    current_user: CurrentUser,
):
    published_problems = (
        db.query(Problem.id).filter(Problem.is_published.is_(True)).count()
    )

    my_submissions = db.query(Submission).filter(
        Submission.user_id == current_user.id
    )
    total_submissions = my_submissions.count()
    attempted_problems = (
        db.query(func.count(func.distinct(Submission.problem_id)))
        .filter(Submission.user_id == current_user.id)
        .scalar()
        or 0
    )
    solved_problems = (
        db.query(func.count(func.distinct(Submission.problem_id)))
        .filter(
            Submission.user_id == current_user.id,
            Submission.verdict == SubmissionVerdict.AC,
            Submission.is_released.is_(True),
        )
        .scalar()
        or 0
    )
    accepted_submissions = my_submissions.filter(
        Submission.verdict == SubmissionVerdict.AC,
        Submission.is_released.is_(True),
    ).count()
    pending_submissions = my_submissions.filter(
        Submission.status.in_([SubmissionStatus.QUEUED, SubmissionStatus.RUNNING])
        | (Submission.is_released.is_(False))
    ).count()

    avg_score_raw = (
        db.query(func.avg(Submission.score))
        .filter(
            Submission.user_id == current_user.id,
            Submission.status == SubmissionStatus.COMPLETED,
            Submission.is_released.is_(True),
        )
        .scalar()
    )
    average_score = round(float(avg_score_raw), 2) if avg_score_raw is not None else 0.0

    recent_rows = (
        my_submissions.order_by(Submission.id.desc()).limit(10).all()
    )

    return StudentDashboardResponse(
        total_published_problems=published_problems,
        attempted_problems=attempted_problems,
        solved_problems=solved_problems,
        total_submissions=total_submissions,
        accepted_submissions=accepted_submissions,
        pending_submissions=pending_submissions,
        average_score=average_score,
        recent_submissions=[_to_summary(row, is_student=True) for row in recent_rows],
    )


@router.get("/teacher", response_model=TeacherDashboardResponse)
def get_teacher_dashboard(
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    problem_query = db.query(Problem)
    if current_user.role == UserRole.TEACHER:
        problem_query = problem_query.filter(Problem.created_by == current_user.id)

    total_problems = problem_query.count()
    published_problems = problem_query.filter(Problem.is_published.is_(True)).count()
    draft_problems = total_problems - published_problems

    problem_ids_subquery = problem_query.with_entities(Problem.id)
    sub_query = db.query(Submission).filter(
        Submission.problem_id.in_(problem_ids_subquery)
    )

    total_submissions = sub_query.count()
    accepted_submissions = sub_query.filter(
        Submission.verdict == SubmissionVerdict.AC
    ).count()
    pending_submissions = sub_query.filter(
        Submission.status.in_([SubmissionStatus.QUEUED, SubmissionStatus.RUNNING])
    ).count()
    unreleased_submissions = sub_query.filter(
        Submission.is_released.is_(False)
    ).count()

    pending_test_cases = (
        db.query(TestCase)
        .filter(
            TestCase.problem_id.in_(problem_ids_subquery),
            TestCase.approval_status == TestCaseApprovalStatus.PENDING,
        )
        .count()
    )

    recent_rows = sub_query.order_by(Submission.id.desc()).limit(10).all()

    return TeacherDashboardResponse(
        total_problems=total_problems,
        published_problems=published_problems,
        draft_problems=draft_problems,
        total_submissions=total_submissions,
        accepted_submissions=accepted_submissions,
        pending_submissions=pending_submissions,
        unreleased_submissions=unreleased_submissions,
        pending_test_case_approvals=pending_test_cases,
        recent_submissions=[_to_summary(row, is_student=False) for row in recent_rows],
    )


@router.get("/admin", response_model=AdminDashboardResponse)
def get_admin_dashboard(
    db: DbSession,
    current_admin: AdminOnly,
):
    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.is_active.is_(True)).count()
    verified_users = db.query(User).filter(User.is_verified.is_(True)).count()
    admin_count = db.query(User).filter(User.role == UserRole.ADMIN).count()
    teacher_count = db.query(User).filter(User.role == UserRole.TEACHER).count()
    student_count = db.query(User).filter(User.role == UserRole.STUDENT).count()

    total_problems = db.query(Problem).count()
    published_problems = db.query(Problem).filter(Problem.is_published.is_(True)).count()

    total_submissions = db.query(Submission).count()
    accepted_submissions = (
        db.query(Submission).filter(Submission.verdict == SubmissionVerdict.AC).count()
    )
    pending_submissions = (
        db.query(Submission)
        .filter(
            Submission.status.in_([SubmissionStatus.QUEUED, SubmissionStatus.RUNNING])
        )
        .count()
    )
    failed_submissions = (
        db.query(Submission)
        .filter(Submission.status == SubmissionStatus.FAILED)
        .count()
    )

    q_status = queue_client.get_status()
    exec_provider = get_execution_provider()

    return AdminDashboardResponse(
        total_users=total_users,
        active_users=active_users,
        verified_users=verified_users,
        admin_count=admin_count,
        teacher_count=teacher_count,
        student_count=student_count,
        total_problems=total_problems,
        published_problems=published_problems,
        total_submissions=total_submissions,
        accepted_submissions=accepted_submissions,
        pending_submissions=pending_submissions,
        failed_submissions=failed_submissions,
        execution_queue=ExecutionQueueStatus(
            connected=bool(q_status["connected"]),
            queue_name=str(q_status["queue_name"]),
            queue_length=q_status["queue_length"],
            execution_provider=exec_provider.provider_name,
            execution_provider_healthy=exec_provider.health_check(),
        ),
    )
