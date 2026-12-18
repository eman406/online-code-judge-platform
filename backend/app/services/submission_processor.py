import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.ai import AIProvider, run_ai_evaluation
from app.core.config import settings
from app.models import (
    AIEvaluationStatus,
    Problem,
    Submission,
    SubmissionStatus,
    SubmissionTestResult,
    SubmissionVerdict,
    TestCase,
    TestCaseApprovalStatus,
)
from app.services.email_service import send_submission_notification_email
from app.services.execution import (
    CodeExecutionProvider,
    ExecutionRequest,
    get_execution_provider,
)
from app.services.scoring_service import (
    calculate_execution_score,
    calculate_final_score,
)

logger = logging.getLogger(__name__)

_VERDICT_PRIORITY = [
    SubmissionVerdict.IE,
    SubmissionVerdict.CE,
    SubmissionVerdict.MLE,
    SubmissionVerdict.TLE,
    SubmissionVerdict.OLE,
    SubmissionVerdict.RE,
    SubmissionVerdict.WA,
]


def _aggregate_verdict(verdicts: list[SubmissionVerdict]) -> SubmissionVerdict:
    if not verdicts:
        return SubmissionVerdict.IE
    for candidate in _VERDICT_PRIORITY:
        if candidate in verdicts:
            return candidate
    return SubmissionVerdict.AC


def process_submission(
    db: Session,
    submission_id: int,
    *,
    execution_provider: CodeExecutionProvider | None = None,
    ai_provider: AIProvider | None = None,
    run_ai: bool | None = None,
    notify_user: bool = False,
    claim_queued: bool = True,
) -> Submission | None:
    """Process one queued submission through isolated execution, scoring, and optional AI review."""
    if claim_queued:
        now = datetime.now(UTC)
        claimed = (
            db.query(Submission)
            .filter(
                Submission.id == submission_id,
                Submission.status == SubmissionStatus.QUEUED,
            )
            .update(
                {
                    "status": SubmissionStatus.RUNNING,
                    "started_at": now,
                    "heartbeat_at": now,
                    "error_message": None,
                },
                synchronize_session=False,
            )
        )
        db.commit()
        if claimed == 0:
            logger.info(
                "Submission %s not claimed (missing or already processing/completed)",
                submission_id,
            )
            return db.query(Submission).filter(Submission.id == submission_id).first()

    submission = db.query(Submission).filter(Submission.id == submission_id).first()
    if not submission:
        logger.warning("Submission %s not found for processing", submission_id)
        return None

    try:
        problem = db.query(Problem).filter(Problem.id == submission.problem_id).first()
        if not problem:
            submission.status = SubmissionStatus.FAILED
            submission.verdict = SubmissionVerdict.IE
            submission.error_message = "Associated problem no longer exists."
            submission.completed_at = datetime.now(UTC)
            db.commit()
            db.refresh(submission)
            return submission

        approved_cases = (
            db.query(TestCase)
            .filter(
                TestCase.problem_id == problem.id,
                TestCase.approval_status == TestCaseApprovalStatus.APPROVED,
            )
            .order_by(TestCase.order_index, TestCase.id)
            .all()
        )

        now = datetime.now(UTC)
        submission.status = SubmissionStatus.RUNNING
        if submission.started_at is None:
            submission.started_at = now
        submission.heartbeat_at = now
        submission.error_message = None
        db.query(SubmissionTestResult).filter(
            SubmissionTestResult.submission_id == submission.id
        ).delete(synchronize_session=False)
        db.flush()

        if not approved_cases:
            submission.status = SubmissionStatus.FAILED
            submission.verdict = SubmissionVerdict.IE
            submission.total_test_cases = 0
            submission.passed_test_cases = 0
            submission.error_message = "Problem has no approved test cases to evaluate."
            submission.completed_at = datetime.now(UTC)
            db.commit()
            db.refresh(submission)
            return submission

        provider = execution_provider or get_execution_provider()
        case_outcomes: list[tuple[TestCase, bool]] = []
        verdicts: list[SubmissionVerdict] = []
        max_time_ms: int | None = None
        max_memory_kb: int | None = None
        compile_output: str | None = None
        internal_error_message: str | None = None

        for test_case in approved_cases:
            req = ExecutionRequest(
                source_code=submission.source_code,
                language=submission.language,
                stdin=test_case.input_data,
                expected_output=test_case.expected_output,
                time_limit_ms=problem.time_limit_ms,
                memory_limit_kb=problem.memory_limit_kb,
                output_limit_kb=problem.output_limit_kb,
            )
            result = provider.execute(req)

            if result.verdict == SubmissionVerdict.IE:
                internal_error_message = (
                    result.error_message or "External code execution service error."
                )
                verdicts.append(SubmissionVerdict.IE)
                break

            if result.compile_output and not compile_output:
                compile_output = result.compile_output

            passed = result.verdict == SubmissionVerdict.AC
            verdicts.append(result.verdict)
            case_outcomes.append((test_case, passed))

            if result.execution_time_ms is not None:
                max_time_ms = (
                    result.execution_time_ms
                    if max_time_ms is None
                    else max(max_time_ms, result.execution_time_ms)
                )
            if result.memory_used_kb is not None:
                max_memory_kb = (
                    result.memory_used_kb
                    if max_memory_kb is None
                    else max(max_memory_kb, result.memory_used_kb)
                )

            db.add(
                SubmissionTestResult(
                    submission_id=submission.id,
                    test_case_id=test_case.id,
                    snapshot_is_hidden=test_case.is_hidden,
                    snapshot_points=test_case.points,
                    snapshot_order_index=test_case.order_index,
                    passed=passed,
                    verdict=result.verdict,
                    execution_time_ms=result.execution_time_ms,
                    memory_used_kb=result.memory_used_kb,
                    actual_output=result.stdout,
                    error_output=result.stderr or result.error_message,
                )
            )
            submission.heartbeat_at = datetime.now(UTC)

            if result.verdict == SubmissionVerdict.CE:
                # Compilation failed; mark remaining test cases as failed/CE without re-compiling.
                for remaining in approved_cases[len(case_outcomes) :]:
                    case_outcomes.append((remaining, False))
                    db.add(
                        SubmissionTestResult(
                            submission_id=submission.id,
                            test_case_id=remaining.id,
                            snapshot_is_hidden=remaining.is_hidden,
                            snapshot_points=remaining.points,
                            snapshot_order_index=remaining.order_index,
                            passed=False,
                            verdict=SubmissionVerdict.CE,
                        )
                    )
                break

        if internal_error_message is not None:
            submission.status = SubmissionStatus.FAILED
            submission.verdict = SubmissionVerdict.IE
            submission.error_message = internal_error_message
            submission.total_test_cases = len(approved_cases)
            submission.passed_test_cases = 0
            submission.execution_score = 0.0
            submission.score = 0.0
            submission.completed_at = datetime.now(UTC)
            db.commit()
            db.refresh(submission)
            return submission

        overall_verdict = _aggregate_verdict(verdicts)
        passed_count = sum(1 for _, passed in case_outcomes if passed)

        submission.status = SubmissionStatus.COMPLETED
        submission.verdict = overall_verdict
        submission.total_test_cases = len(approved_cases)
        submission.passed_test_cases = passed_count
        submission.execution_time_ms = max_time_ms
        submission.memory_used_kb = max_memory_kb
        submission.compile_output = compile_output
        submission.max_score = float(problem.max_score)
        submission.execution_score = calculate_execution_score(problem, case_outcomes)
        submission.is_released = problem.auto_release_results
        if submission.is_released:
            submission.released_at = datetime.now(UTC)
        submission.completed_at = datetime.now(UTC)
        db.flush()

        should_run_ai = settings.AI_ENABLED if run_ai is None else run_ai
        ai_score: float | None = None
        if should_run_ai:
            ai_record = run_ai_evaluation(
                db,
                submission=submission,
                problem=problem,
                ai_provider=ai_provider,
            )
            if ai_record.status == AIEvaluationStatus.COMPLETED:
                ai_score = ai_record.overall_score

        submission.ai_score = ai_score
        submission.score = calculate_final_score(
            problem=problem,
            execution_score=submission.execution_score,
            ai_score=ai_score,
            override_score=submission.override_score,
        )

        db.commit()
        db.refresh(submission)

        if notify_user and submission.is_released and submission.user:
            send_submission_notification_email(
                to_email=submission.user.email,
                full_name=submission.user.full_name,
                problem_title=problem.title,
                verdict=submission.verdict.value,
                score=submission.score,
                max_score=submission.max_score,
            )

        return submission
    except Exception as exc:
        logger.exception("Unexpected error processing submission %s", submission_id)
        db.rollback()
        failed_sub = db.query(Submission).filter(Submission.id == submission_id).first()
        if failed_sub:
            failed_sub.status = SubmissionStatus.FAILED
            failed_sub.verdict = SubmissionVerdict.IE
            failed_sub.error_message = (
                f"Internal worker error ({type(exc).__name__})."
            )
            failed_sub.completed_at = datetime.now(UTC)
            db.commit()
            db.refresh(failed_sub)
        return failed_sub
