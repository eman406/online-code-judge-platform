import math

from app.models.problem import Problem, ScoringMode
from app.models.test_case import TestCase


def _require_finite(value: float, name: str) -> float:
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be a finite number")
    return numeric


def calculate_execution_score(
    problem: Problem,
    case_outcomes: list[tuple[TestCase, bool]],
) -> float:
    """Compute execution score using partial or all-or-nothing scoring."""
    if not case_outcomes:
        return 0.0

    max_score = float(problem.max_score)
    if problem.scoring_mode == ScoringMode.ALL_OR_NOTHING:
        return max_score if all(passed for _, passed in case_outcomes) else 0.0

    total_points = sum(max(0, tc.points) for tc, _ in case_outcomes)
    if total_points <= 0:
        passed_count = sum(1 for _, passed in case_outcomes if passed)
        return round((passed_count / len(case_outcomes)) * max_score, 2)

    earned_points = sum(
        max(0, tc.points) for tc, passed in case_outcomes if passed
    )
    return round((earned_points / total_points) * max_score, 2)


def calculate_final_score(
    *,
    problem: Problem,
    execution_score: float,
    ai_score: float | None = None,
    override_score: float | None = None,
) -> float:
    """Combine execution score and optional AI score with configured weights."""
    max_score = float(problem.max_score)
    if override_score is not None:
        finite_override = _require_finite(override_score, "override_score")
        return round(max(0.0, min(max_score, finite_override)), 2)

    finite_exec = _require_finite(execution_score, "execution_score")
    exec_w = max(0.0, _require_finite(problem.execution_weight, "execution_weight"))
    ai_w = max(0.0, _require_finite(problem.ai_weight, "ai_weight"))

    if ai_w > 0 and ai_score is not None and (exec_w + ai_w) > 0:
        finite_ai = _require_finite(ai_score, "ai_score")
        exec_pct = (finite_exec / max_score) * 100.0 if max_score > 0 else 0.0
        clamped_ai = max(0.0, min(100.0, finite_ai))
        combined_pct = ((exec_pct * exec_w) + (clamped_ai * ai_w)) / (exec_w + ai_w)
        return round((combined_pct / 100.0) * max_score, 2)

    return round(max(0.0, min(max_score, finite_exec)), 2)
