import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.db.session import engine
from app.models import (
    AIEvaluation,
    AIEvaluationStatus,
    AuthToken,
    AuthTokenType,
    Problem,
    ProblemDifficulty,
    ProgrammingLanguage,
    Submission,
    SubmissionStatus,
    SubmissionTestResult,
    SubmissionVerdict,
    TestCase,
    TestCaseApprovalStatus,
    TestCaseSource,
)


def test_alembic_revision_chain_and_tables_exist():
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(alembic_cfg)

    heads = script.get_heads()
    assert heads == ["9b2bbca672ab"]

    revisions = [rev.revision for rev in script.walk_revisions()]
    assert revisions == ["9b2bbca672ab", "8b8170245cd6", "595ac4346a56", "c16cac910c4a"]

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected_tables = {
        "users",
        "auth_tokens",
        "problems",
        "test_cases",
        "submissions",
        "submission_test_results",
        "ai_evaluations",
        "alembic_version",
    }
    assert expected_tables.issubset(tables)


def test_models_creation_relationships_and_hidden_test_protection(
    db_session, teacher_user, student_user
):
    auth_token = AuthToken(
        user_id=student_user.id,
        token_hash=f"sha256-{uuid.uuid4().hex}",
        token_type=AuthTokenType.EMAIL_VERIFICATION,
        expires_at=datetime.now(UTC) + timedelta(hours=24),
    )
    db_session.add(auth_token)

    problem = Problem(
        title="Two Sum",
        slug=f"two-sum-{uuid.uuid4().hex[:8]}",
        description="Find two indices that add up to target.",
        difficulty=ProblemDifficulty.EASY,
        constraints="2 <= n <= 10^4",
        supported_languages=["python", "cpp", "java"],
        starter_code={"python": "def solve():\n    pass"},
        is_published=True,
        created_by=teacher_user.id,
    )
    db_session.add(problem)
    db_session.flush()

    public_case = TestCase(
        problem_id=problem.id,
        input_data="2 7 11 15\n9",
        expected_output="0 1",
        is_hidden=False,
        points=20,
        order_index=0,
        source=TestCaseSource.MANUAL,
        approval_status=TestCaseApprovalStatus.APPROVED,
        reviewed_by=teacher_user.id,
    )
    hidden_case = TestCase(
        problem_id=problem.id,
        input_data="3 2 4\n6",
        expected_output="1 2",
        is_hidden=True,
        points=80,
        order_index=1,
        source=TestCaseSource.AI_GENERATED,
        approval_status=TestCaseApprovalStatus.PENDING,
        explanation="Edge case with unsorted input",
    )
    db_session.add_all([public_case, hidden_case])
    db_session.flush()

    submission = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print('0 1')",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.WA,
        score=20.0,
        max_score=100.0,
        passed_test_cases=1,
        total_test_cases=2,
        execution_time_ms=45,
        memory_used_kb=10240,
    )
    db_session.add(submission)
    db_session.flush()

    res_public = SubmissionTestResult(
        submission_id=submission.id,
        test_case_id=public_case.id,
        passed=True,
        verdict=SubmissionVerdict.AC,
        execution_time_ms=20,
        memory_used_kb=9000,
        actual_output="0 1",
    )
    res_hidden = SubmissionTestResult(
        submission_id=submission.id,
        test_case_id=hidden_case.id,
        passed=False,
        verdict=SubmissionVerdict.WA,
        execution_time_ms=25,
        memory_used_kb=10240,
        actual_output="0 1",
        error_output="Wrong answer on secret input",
    )
    ai_eval = AIEvaluation(
        submission_id=submission.id,
        model_name="gemini-2.5-flash",
        prompt_version="v1",
        status=AIEvaluationStatus.COMPLETED,
        overall_score=65.0,
        rubric_scores={"correctness": 40, "complexity": 80, "readability": 75},
        feedback_summary="Handles sample case but hardcodes output.",
        strengths=["Clean output format"],
        improvements=["Implement hash map lookup for O(n) solution"],
    )
    db_session.add_all([res_public, res_hidden, ai_eval])
    db_session.commit()

    db_session.refresh(problem)
    db_session.refresh(submission)
    db_session.refresh(student_user)
    db_session.refresh(teacher_user)

    assert auth_token in student_user.auth_tokens
    assert problem in teacher_user.created_problems
    assert len(problem.test_cases) == 2
    assert submission.user.id == student_user.id
    assert submission.problem.id == problem.id
    assert len(submission.test_results) == 2
    assert submission.ai_evaluation.overall_score == 65.0

    # Hidden test data protection by design
    assert public_case.is_visible_to_students is True
    assert hidden_case.is_visible_to_students is False
    assert "input_data" not in hidden_case.to_student_safe_dict()
    assert "expected_output" not in hidden_case.to_student_safe_dict()
    assert "3 2 4" not in repr(hidden_case)
    assert "1 2" not in repr(hidden_case)

    safe_hidden_result = res_hidden.to_student_safe_dict()
    assert "actual_output" not in safe_hidden_result
    assert "error_output" not in safe_hidden_result

    safe_public_result = res_public.to_student_safe_dict()
    assert safe_public_result["actual_output"] == "0 1"


def test_foreign_key_and_unique_constraints(db_session, teacher_user, student_user):
    bad_problem = Problem(
        title="Orphan Problem",
        slug=f"orphan-{uuid.uuid4().hex[:8]}",
        description="Should fail FK",
        created_by=999999999,
    )
    db_session.add(bad_problem)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    problem = Problem(
        title="Valid Problem",
        slug=f"valid-{uuid.uuid4().hex[:8]}",
        description="Valid description",
        created_by=teacher_user.id,
    )
    db_session.add(problem)
    db_session.flush()

    test_case = TestCase(
        problem_id=problem.id,
        input_data="1",
        expected_output="1",
    )
    db_session.add(test_case)
    db_session.flush()

    submission = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.CPP,
        source_code="int main() { return 0; }",
    )
    db_session.add(submission)
    db_session.flush()

    r1 = SubmissionTestResult(
        submission_id=submission.id,
        test_case_id=test_case.id,
        passed=True,
        verdict=SubmissionVerdict.AC,
    )
    r2 = SubmissionTestResult(
        submission_id=submission.id,
        test_case_id=test_case.id,
        passed=False,
        verdict=SubmissionVerdict.WA,
    )
    db_session.add_all([r1, r2])
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
