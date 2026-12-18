import logging

import httpx
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.provider import AIProvider, get_ai_provider
from app.ai.schemas import AIContext
from app.models import AIEvaluation, AIEvaluationStatus, Problem, Submission

logger = logging.getLogger(__name__)


def build_sanitized_ai_context(submission: Submission, problem: Problem) -> AIContext:
    """Construct AI context strictly excluding hidden test cases and reference solutions."""
    return AIContext(
        problem_title=problem.title,
        problem_description=problem.description,
        constraints=problem.constraints,
        language=submission.language.value,
        source_code=submission.source_code,
        execution_verdict=submission.verdict.value,
        passed_test_cases=submission.passed_test_cases,
        total_test_cases=submission.total_test_cases,
    )


def run_ai_evaluation(
    db: Session,
    *,
    submission: Submission,
    problem: Problem,
    ai_provider: AIProvider | None = None,
) -> AIEvaluation:
    """Run optional AI evaluation without ever letting failures abort execution."""
    provider = ai_provider or get_ai_provider()
    existing = (
        db.query(AIEvaluation)
        .filter(AIEvaluation.submission_id == submission.id)
        .first()
    )
    record = existing or AIEvaluation(
        submission_id=submission.id,
        model_name=getattr(provider, "model_name", "unknown"),
        provider_name=getattr(provider, "provider_name", "unknown"),
        prompt_version="v1",
        status=AIEvaluationStatus.PENDING,
    )
    if existing is None:
        db.add(record)
        try:
            with db.begin_nested():
                db.flush()
        except IntegrityError:
            existing = (
                db.query(AIEvaluation)
                .filter(AIEvaluation.submission_id == submission.id)
                .first()
            )
            if existing is None:
                raise
            record = existing

    was_completed = record.status == AIEvaluationStatus.COMPLETED
    try:
        context = build_sanitized_ai_context(submission, problem)
        payload = provider.evaluate(context)
        record.status = AIEvaluationStatus.COMPLETED
        record.provider_name = payload.provider_name
        record.model_name = payload.model_name
        record.overall_score = payload.overall_score
        record.rubric_scores = payload.rubric_scores
        record.feedback_summary = payload.feedback_summary
        record.strengths = payload.strengths
        record.improvements = payload.improvements
        record.suspicious_patterns = payload.suspicious_patterns
        record.is_hardcoded_suspected = payload.is_hardcoded_suspected
        record.error_message = None
    except (
        RuntimeError,
        ValueError,
        TypeError,
        KeyError,
        OSError,
        httpx.HTTPError,
    ) as exc:
        logger.warning("AI evaluation failed safely (%s)", type(exc).__name__)
        if not was_completed:
            record.status = AIEvaluationStatus.FAILED
            record.overall_score = None
            record.error_message = f"AI evaluation unavailable ({type(exc).__name__})"

    db.flush()
    return record
