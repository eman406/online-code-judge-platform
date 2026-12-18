from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.ai import run_ai_evaluation
from app.api.deps import get_current_user, require_roles
from app.api.problems import _assert_can_manage_problem, _get_problem_or_404
from app.db.session import get_db
from app.models import (
    Problem,
    ProgrammingLanguage,
    Submission,
    SubmissionStatus,
    SubmissionVerdict,
    TestCase,
    TestCaseApprovalStatus,
    User,
    UserRole,
)
from app.schemas.submission import (
    AIEvaluationResponse,
    LanguageResponse,
    PaginatedSubmissionsResponse,
    ReleaseControlRequest,
    SampleRunCaseResult,
    SampleRunRequest,
    SampleRunResponse,
    ScoreOverrideRequest,
    SubmissionCreate,
    SubmissionCreateResponse,
    SubmissionStudentDetailResponse,
    SubmissionSummaryResponse,
    SubmissionTeacherDetailResponse,
    SubmissionTestResultTeacherResponse,
)
from app.services.execution import ExecutionRequest, get_execution_provider
from app.services.language_registry import list_supported_languages
from app.services.queue_service import queue_client
from app.services.scoring_service import calculate_final_score
from app.services.submission_processor import _aggregate_verdict

router = APIRouter(prefix="/submissions", tags=["Submissions"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
TeacherOrAdmin = Annotated[
    User, Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))
]


def _get_submission_or_404(db: Session, submission_id: int) -> Submission:
    submission = db.query(Submission).filter(Submission.id == submission_id).first()
    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found",
        )
    return submission


def _can_manage_submission(submission: Submission, user: User) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    return (
        user.role == UserRole.TEACHER
        and submission.problem is not None
        and submission.problem.created_by == user.id
    )


def _to_summary(submission: Submission, *, is_student: bool) -> SubmissionSummaryResponse:
    masked = is_student and not submission.is_released
    return SubmissionSummaryResponse(
        id=submission.id,
        user_id=submission.user_id,
        problem_id=submission.problem_id,
        language=submission.language,
        status=submission.status,
        verdict=SubmissionVerdict.PENDING if masked else submission.verdict,
        score=None if masked else submission.score,
        max_score=submission.max_score,
        passed_test_cases=None if masked else submission.passed_test_cases,
        total_test_cases=None if masked else submission.total_test_cases,
        execution_time_ms=None if masked else submission.execution_time_ms,
        memory_used_kb=None if masked else submission.memory_used_kb,
        is_released=submission.is_released,
        results_pending_release=masked,
        created_at=submission.created_at,
        completed_at=submission.completed_at,
    )


def _enforce_execution_rate_limit(user_id: int) -> None:
    if not queue_client.check_rate_limit(
        f"codejudge:rl:exec:{user_id}", limit=20, window_seconds=60
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many code execution requests. Please wait a minute and try again.",
        )


@router.get("/languages", response_model=list[LanguageResponse])
def get_supported_languages():
    return list_supported_languages()


@router.post("/problems/{problem_id}/run", response_model=SampleRunResponse)
def run_sample_tests(
    problem_id: int,
    payload: SampleRunRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    """Execute code against approved public sample test cases only (never hidden cases)."""
    _enforce_execution_rate_limit(current_user.id)
    problem = _get_problem_or_404(db, problem_id)
    is_privileged = current_user.role == UserRole.ADMIN or (
        current_user.role == UserRole.TEACHER and problem.created_by == current_user.id
    )
    if problem.is_archived or (not problem.is_published and not is_privileged):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Problem not found",
        )
    if payload.language.value not in problem.supported_languages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Language '{payload.language.value}' is not enabled for this problem",
        )

    public_cases = (
        db.query(TestCase)
        .filter(
            TestCase.problem_id == problem.id,
            TestCase.is_hidden.is_(False),
            TestCase.approval_status == TestCaseApprovalStatus.APPROVED,
        )
        .order_by(TestCase.order_index, TestCase.id)
        .all()
    )
    if not public_cases:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No approved public sample test cases are available for this problem",
        )

    provider = get_execution_provider()
    results: list[SampleRunCaseResult] = []
    verdicts: list[SubmissionVerdict] = []
    compile_output: str | None = None

    for tc in public_cases:
        exec_res = provider.execute(
            ExecutionRequest(
                source_code=payload.source_code,
                language=payload.language,
                stdin=tc.input_data,
                expected_output=tc.expected_output,
                time_limit_ms=problem.time_limit_ms,
                memory_limit_kb=problem.memory_limit_kb,
                output_limit_kb=problem.output_limit_kb,
            )
        )
        if exec_res.compile_output and not compile_output:
            compile_output = exec_res.compile_output
        passed = exec_res.verdict == SubmissionVerdict.AC
        verdicts.append(exec_res.verdict)

        results.append(
            SampleRunCaseResult(
                test_case_id=tc.id,
                passed=passed,
                verdict=exec_res.verdict,
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                actual_output=exec_res.stdout,
                error_output=exec_res.stderr or exec_res.error_message,
                execution_time_ms=exec_res.execution_time_ms,
                memory_used_kb=exec_res.memory_used_kb,
            )
        )
        if exec_res.verdict in {SubmissionVerdict.CE, SubmissionVerdict.IE}:
            break

    overall_verdict = _aggregate_verdict(verdicts)
    passed_count = sum(1 for r in results if r.passed)
    return SampleRunResponse(
        problem_id=problem.id,
        language=payload.language,
        verdict=overall_verdict,
        passed_test_cases=passed_count,
        total_test_cases=len(public_cases),
        compile_output=compile_output,
        results=results,
    )


@router.post(
    "/",
    response_model=SubmissionCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_submission(
    payload: SubmissionCreate,
    db: DbSession,
    current_user: CurrentUser,
):
    _enforce_execution_rate_limit(current_user.id)
    problem = _get_problem_or_404(db, payload.problem_id)

    is_privileged = current_user.role == UserRole.ADMIN or (
        current_user.role == UserRole.TEACHER and problem.created_by == current_user.id
    )
    if problem.is_archived or (not problem.is_published and not is_privileged):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Problem not found",
        )

    if payload.language.value not in problem.supported_languages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Language '{payload.language.value}' is not enabled for this problem",
        )

    submission = Submission(
        user_id=current_user.id,
        problem_id=problem.id,
        language=payload.language,
        source_code=payload.source_code,
        status=SubmissionStatus.QUEUED,
        verdict=SubmissionVerdict.PENDING,
        max_score=float(problem.max_score),
        is_released=problem.auto_release_results,
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    dispatched = queue_client.enqueue_submission(submission.id)
    summary = _to_summary(
        submission,
        is_student=current_user.role == UserRole.STUDENT,
    )
    return SubmissionCreateResponse(
        **summary.model_dump(),
        queue_dispatched=dispatched,
    )


@router.get("/", response_model=PaginatedSubmissionsResponse)
def list_submissions(
    db: DbSession,
    current_user: CurrentUser,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    problem_id: Annotated[int | None, Query(ge=1)] = None,
    user_id: Annotated[int | None, Query(ge=1)] = None,
    status_filter: Annotated[SubmissionStatus | None, Query(alias="status")] = None,
    verdict: Annotated[SubmissionVerdict | None, Query()] = None,
    language: Annotated[ProgrammingLanguage | None, Query()] = None,
):
    query = db.query(Submission)

    if current_user.role == UserRole.STUDENT:
        query = query.filter(Submission.user_id == current_user.id)
    elif current_user.role == UserRole.TEACHER:
        owned_problem_ids = db.query(Problem.id).filter(
            Problem.created_by == current_user.id
        )
        query = query.filter(
            (Submission.problem_id.in_(owned_problem_ids))
            | (Submission.user_id == current_user.id)
        )
        if user_id is not None:
            query = query.filter(Submission.user_id == user_id)
    else:
        if user_id is not None:
            query = query.filter(Submission.user_id == user_id)

    if problem_id is not None:
        query = query.filter(Submission.problem_id == problem_id)
    if status_filter is not None:
        query = query.filter(Submission.status == status_filter)
    if verdict is not None:
        if current_user.role == UserRole.STUDENT:
            query = query.filter(
                Submission.verdict == verdict,
                Submission.is_released.is_(True),
            )
        else:
            query = query.filter(Submission.verdict == verdict)
    if language is not None:
        query = query.filter(Submission.language == language)

    total = query.count()
    rows = query.order_by(Submission.id.desc()).offset(skip).limit(limit).all()

    is_student = current_user.role == UserRole.STUDENT
    return PaginatedSubmissionsResponse(
        items=[_to_summary(sub, is_student=is_student) for sub in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{submission_id}",
    response_model=SubmissionTeacherDetailResponse | SubmissionStudentDetailResponse,
)
def get_submission_detail(
    submission_id: int,
    db: DbSession,
    current_user: CurrentUser,
):
    submission = _get_submission_or_404(db, submission_id)
    can_manage = _can_manage_submission(submission, current_user)
    is_owner = submission.user_id == current_user.id

    if not can_manage and not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this submission",
        )

    if can_manage:
        teacher_results = [
            SubmissionTestResultTeacherResponse(
                id=res.id,
                submission_id=res.submission_id,
                test_case_id=res.test_case_id,
                passed=res.passed,
                verdict=res.verdict.value,
                execution_time_ms=res.execution_time_ms,
                memory_used_kb=res.memory_used_kb,
                is_hidden=(
                    res.test_case.is_hidden
                    if res.test_case
                    else res.snapshot_is_hidden
                ),
                actual_output=res.actual_output,
                error_output=res.error_output,
            )
            for res in submission.test_results
        ]
        summary = _to_summary(submission, is_student=False)
        return SubmissionTeacherDetailResponse(
            **summary.model_dump(),
            source_code=submission.source_code,
            execution_score=submission.execution_score,
            ai_score=submission.ai_score,
            override_score=submission.override_score,
            compile_output=submission.compile_output,
            error_message=submission.error_message,
            override_reason=submission.override_reason,
            overridden_by=submission.overridden_by,
            overridden_at=submission.overridden_at,
            released_at=submission.released_at,
            released_by=submission.released_by,
            test_results=teacher_results,
            ai_evaluation=submission.ai_evaluation,
        )

    summary = _to_summary(submission, is_student=True)
    if not submission.is_released:
        return SubmissionStudentDetailResponse(
            **summary.model_dump(),
            source_code=submission.source_code,
            execution_score=None,
            ai_score=None,
            override_score=None,
            compile_output=None,
            error_message="Results have not been released yet.",
            test_results=[],
            ai_evaluation=None,
        )

    # Hidden test data is strictly stripped via to_student_safe_dict().
    safe_results = [res.to_student_safe_dict() for res in submission.test_results]
    return SubmissionStudentDetailResponse(
        **summary.model_dump(),
        source_code=submission.source_code,
        execution_score=submission.execution_score,
        ai_score=submission.ai_score,
        override_score=submission.override_score,
        compile_output=submission.compile_output,
        error_message=submission.error_message,
        test_results=safe_results,
        ai_evaluation=submission.ai_evaluation,
    )


@router.patch(
    "/{submission_id}/override",
    response_model=SubmissionSummaryResponse,
)
def override_submission_score(
    submission_id: int,
    payload: ScoreOverrideRequest,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    submission = _get_submission_or_404(db, submission_id)
    if not _can_manage_submission(submission, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to override this submission score",
        )

    if payload.override_score > submission.max_score:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"override_score cannot exceed max_score ({submission.max_score})",
        )

    submission.override_score = round(payload.override_score, 2)
    submission.override_reason = payload.override_reason.strip()
    submission.overridden_by = current_user.id
    submission.overridden_at = datetime.now(UTC)
    submission.score = calculate_final_score(
        problem=submission.problem,
        execution_score=submission.execution_score,
        ai_score=submission.ai_score,
        override_score=submission.override_score,
    )
    db.commit()
    db.refresh(submission)
    return _to_summary(submission, is_student=False)


@router.patch(
    "/{submission_id}/release",
    response_model=SubmissionSummaryResponse,
)
def set_submission_release_status(
    submission_id: int,
    payload: ReleaseControlRequest,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    submission = _get_submission_or_404(db, submission_id)
    if not _can_manage_submission(submission, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to manage release controls for this submission",
        )

    submission.is_released = payload.is_released
    submission.released_by = current_user.id if payload.is_released else None
    submission.released_at = datetime.now(UTC) if payload.is_released else None
    db.commit()
    db.refresh(submission)
    return _to_summary(submission, is_student=False)


@router.post("/problems/{problem_id}/release-results")
def bulk_release_problem_results(
    problem_id: int,
    payload: ReleaseControlRequest,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    problem = _get_problem_or_404(db, problem_id)
    _assert_can_manage_problem(problem, current_user)

    now = datetime.now(UTC) if payload.is_released else None
    released_by = current_user.id if payload.is_released else None
    updated_count = (
        db.query(Submission)
        .filter(Submission.problem_id == problem.id)
        .update(
            {
                "is_released": payload.is_released,
                "released_by": released_by,
                "released_at": now,
            },
            synchronize_session=False,
        )
    )
    db.commit()
    return {
        "problem_id": problem.id,
        "is_released": payload.is_released,
        "updated_submissions": updated_count,
    }


@router.post(
    "/{submission_id}/ai-evaluate",
    response_model=AIEvaluationResponse,
)
def trigger_ai_evaluation(
    submission_id: int,
    db: DbSession,
    current_user: CurrentUser,
):
    _enforce_execution_rate_limit(current_user.id)
    submission = _get_submission_or_404(db, submission_id)
    can_manage = _can_manage_submission(submission, current_user)
    if not can_manage and submission.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to evaluate this submission",
        )

    if current_user.role == UserRole.STUDENT and not submission.is_released:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Results have not been released yet",
        )

    if submission.status in {SubmissionStatus.QUEUED, SubmissionStatus.RUNNING}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submission execution is still in progress",
        )

    evaluation = run_ai_evaluation(
        db,
        submission=submission,
        problem=submission.problem,
    )
    if evaluation.overall_score is not None:
        submission.ai_score = evaluation.overall_score
        submission.score = calculate_final_score(
            problem=submission.problem,
            execution_score=submission.execution_score,
            ai_score=submission.ai_score,
            override_score=submission.override_score,
        )
    db.commit()
    db.refresh(evaluation)
    return evaluation
