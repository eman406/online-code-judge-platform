import base64
import uuid

import pytest
from pydantic import ValidationError

from app.ai import AIProvider, SafeFallbackAIProvider, build_sanitized_ai_context
from app.ai.schemas import AIEvaluationPayload
from app.core.config import settings
from app.models import (
    AIEvaluationStatus,
    Problem,
    ProgrammingLanguage,
    ScoringMode,
    Submission,
    SubmissionStatus,
    SubmissionVerdict,
    TestCase,
    TestCaseApprovalStatus,
    UserRole,
)
from app.services.execution import (
    CodeExecutionProvider,
    ExecutionRequest,
    ExecutionResult,
    get_execution_provider,
)
from app.services.execution.docker_sandbox_provider import (
    DockerSandboxExecutionProvider,
)
from app.services.execution.judge0_provider import Judge0ExecutionProvider
from app.services.scoring_service import (
    calculate_execution_score,
    calculate_final_score,
)
from app.services.submission_processor import process_submission
from tests.conftest import auth_headers_for


class FakeExecutionProvider(CodeExecutionProvider):
    provider_name = "fake"

    def __init__(self, handler):
        self.handler = handler

    def health_check(self) -> bool:
        return True

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        return self.handler(request)


class BrokenAIProvider(AIProvider):
    provider_name = "broken_test_ai"
    model_name = "broken-model"

    def evaluate(self, context):
        raise RuntimeError("Simulated AI provider outage")


def _setup_problem_with_cases(
    db_session,
    teacher_user,
    *,
    scoring_mode: ScoringMode = ScoringMode.PARTIAL,
    execution_weight: float = 0.8,
    ai_weight: float = 0.2,
    auto_release_results: bool = True,
):
    problem = Problem(
        title="Add Two Numbers",
        slug=f"add-two-{uuid.uuid4().hex[:8]}",
        description="Read two numbers and output their sum.",
        scoring_mode=scoring_mode,
        execution_weight=execution_weight,
        ai_weight=ai_weight,
        auto_release_results=auto_release_results,
        supported_languages=["python", "cpp", "java"],
        is_published=True,
        created_by=teacher_user.id,
        reference_solutions={"python": "a,b=map(int,input().split());print(a+b)"},
    )
    db_session.add(problem)
    db_session.flush()

    public_tc = TestCase(
        problem_id=problem.id,
        input_data="2 3",
        expected_output="5",
        is_hidden=False,
        points=25,
        order_index=0,
        approval_status=TestCaseApprovalStatus.APPROVED,
    )
    hidden_tc = TestCase(
        problem_id=problem.id,
        input_data="SECRET_INPUT_42_58",
        expected_output="SECRET_EXPECTED_100",
        is_hidden=True,
        points=75,
        order_index=1,
        approval_status=TestCaseApprovalStatus.APPROVED,
    )
    db_session.add_all([public_tc, hidden_tc])
    db_session.commit()
    return problem, public_tc, hidden_tc


def test_supported_languages_and_submission_validation(
    client, db_session, teacher_user, student_user
):
    lang_res = client.get("/submissions/languages")
    assert lang_res.status_code == 200
    lang_ids = {item["id"] for item in lang_res.json()}
    assert {"python", "cpp", "java"}.issubset(lang_ids)

    problem, _, _ = _setup_problem_with_cases(db_session, teacher_user)
    headers = auth_headers_for(student_user)

    # Disallowed language for problem -> 400
    bad_lang = client.post(
        "/submissions/",
        headers=headers,
        json={
            "problem_id": problem.id,
            "language": "javascript",
            "source_code": "console.log(1);",
        },
    )
    assert bad_lang.status_code == 400

    # Empty / null-byte / oversized code -> 422
    null_byte = client.post(
        "/submissions/",
        headers=headers,
        json={
            "problem_id": problem.id,
            "language": "python",
            "source_code": "print('hi')\x00",
        },
    )
    assert null_byte.status_code == 422

    oversized = client.post(
        "/submissions/",
        headers=headers,
        json={
            "problem_id": problem.id,
            "language": "python",
            "source_code": "a = 1\n" * 20000,
        },
    )
    assert oversized.status_code == 422

    # Valid submission created in QUEUED state
    created = client.post(
        "/submissions/",
        headers=headers,
        json={
            "problem_id": problem.id,
            "language": "python",
            "source_code": "a, b = map(int, input().split())\nprint(a + b)",
        },
    )
    assert created.status_code == 201
    data = created.json()
    assert data["status"] == "queued"
    assert data["verdict"] == "pending"


def test_judge0_verdict_mapping_and_docker_sandbox_flags():
    provider = Judge0ExecutionProvider(base_url="http://judge0.invalid")
    req = ExecutionRequest(
        source_code="print(1)",
        language=ProgrammingLanguage.PYTHON,
        stdin="",
        expected_output="1",
        time_limit_ms=1000,
        memory_limit_kb=65536,
        output_limit_kb=1,
    )

    cases = [
        (3, None, 1000, SubmissionVerdict.AC),
        (4, None, 1000, SubmissionVerdict.WA),
        (5, None, 1000, SubmissionVerdict.TLE),
        (6, None, 1000, SubmissionVerdict.CE),
        (11, None, 1000, SubmissionVerdict.RE),
        (13, None, 1000, SubmissionVerdict.IE),
        (3, None, 131072, SubmissionVerdict.MLE),
    ]
    for status_id, stdout_val, mem_kb, expected_verdict in cases:
        mapped = provider._map_judge0_response(
            {
                "status": {"id": status_id},
                "stdout": stdout_val,
                "time": "0.05",
                "memory": mem_kb,
            },
            req,
        )
        assert mapped.verdict == expected_verdict

    # Output Limit Exceeded detection when stdout exceeds output_limit_kb
    huge_b64 = base64.b64encode(b"x" * 2000).decode("ascii")
    ole_mapped = provider._map_judge0_response(
        {"status": {"id": 3}, "stdout": huge_b64, "time": "0.05", "memory": 1000},
        req,
    )
    assert ole_mapped.verdict == SubmissionVerdict.OLE

    # Unreachable Judge0 returns IE safely without executing in-process
    ie_res = provider.execute(req)
    assert ie_res.verdict == SubmissionVerdict.IE

    # Docker sandbox command enforces network=none, non-root, read-only, pids-limit, cap-drop
    docker_provider = DockerSandboxExecutionProvider()
    cmd = docker_provider.build_sandbox_command(
        language=ProgrammingLanguage.PYTHON,
        work_dir="/tmp/job1",
        inner_command="python3 main.py",
        memory_limit_kb=131072,
    )
    assert "--network=none" in cmd
    assert "--read-only" in cmd
    assert "65534:65534" in cmd
    assert "--pids-limit=32" in cmd
    assert "--cap-drop=ALL" in cmd
    assert "--security-opt=no-new-privileges" in cmd


def test_judge0_runtime_error_keeps_re_and_stderr_diagnostic():
    provider = Judge0ExecutionProvider(base_url="http://judge0.invalid")
    req = ExecutionRequest(
        source_code="raise RuntimeError('sample')",
        language=ProgrammingLanguage.PYTHON,
        stdin="public sample only",
        expected_output="",
        time_limit_ms=1000,
        memory_limit_kb=65536,
        output_limit_kb=1024,
    )
    stderr = base64.b64encode(b"RuntimeError: sample").decode("ascii")

    mapped = provider._map_judge0_response(
        {"status": {"id": 11}, "stderr": stderr},
        req,
    )

    assert mapped.verdict == SubmissionVerdict.RE
    assert mapped.stderr == "RuntimeError: sample"
    assert mapped.compile_output is None


def test_execution_scoring_hidden_protection_and_result_release(
    client, db_session, create_user, teacher_user, student_user
):
    other_student = create_user(role=UserRole.STUDENT)
    problem, _public_tc, _hidden_tc = _setup_problem_with_cases(
        db_session,
        teacher_user,
        scoring_mode=ScoringMode.PARTIAL,
        execution_weight=1.0,
        ai_weight=0.0,
        auto_release_results=False,
    )

    sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print('5')  # ignores stdin",
        status=SubmissionStatus.QUEUED,
        verdict=SubmissionVerdict.PENDING,
        max_score=float(problem.max_score),
        is_released=problem.auto_release_results,
    )
    db_session.add(sub)
    db_session.commit()

    def handler(req: ExecutionRequest) -> ExecutionResult:
        if req.stdin == "2 3":
            return ExecutionResult(
                verdict=SubmissionVerdict.AC,
                stdout="5",
                execution_time_ms=15,
                memory_used_kb=8000,
            )
        return ExecutionResult(
            verdict=SubmissionVerdict.WA,
            stdout="SECRET_ACTUAL_5",
            stderr="SECRET_ERR_TRACE",
            execution_time_ms=18,
            memory_used_kb=8100,
        )

    processed = process_submission(
        db_session,
        sub.id,
        execution_provider=FakeExecutionProvider(handler),
        ai_provider=SafeFallbackAIProvider(),
        run_ai=True,
    )
    assert processed.status == SubmissionStatus.COMPLETED
    assert processed.verdict == SubmissionVerdict.WA
    assert processed.execution_score == 25.0
    assert processed.score == 25.0
    assert processed.is_released is False
    assert processed.ai_evaluation.is_hardcoded_suspected is True

    # Student cannot view another student's submission.
    assert (
        client.get(
            f"/submissions/{sub.id}",
            headers=auth_headers_for(other_student),
        ).status_code
        == 403
    )

    # Before release, student gets masked status without verdict/score/details.
    unreleased_view = client.get(
        f"/submissions/{sub.id}",
        headers=auth_headers_for(student_user),
    )
    assert unreleased_view.status_code == 200
    unrel_data = unreleased_view.json()
    assert unrel_data["results_pending_release"] is True
    assert unrel_data["score"] is None
    assert unrel_data["test_results"] == []

    # Student cannot release or override their own marks.
    assert (
        client.patch(
            f"/submissions/{sub.id}/release",
            headers=auth_headers_for(student_user),
            json={"is_released": True},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/submissions/{sub.id}/override",
            headers=auth_headers_for(student_user),
            json={"override_score": 100, "override_reason": "Please"},
        ).status_code
        == 403
    )

    # Teacher releases results and inspects hidden test details.
    release_res = client.patch(
        f"/submissions/{sub.id}/release",
        headers=auth_headers_for(teacher_user),
        json={"is_released": True},
    )
    assert release_res.status_code == 200
    assert release_res.json()["is_released"] is True

    teacher_view = client.get(
        f"/submissions/{sub.id}",
        headers=auth_headers_for(teacher_user),
    )
    assert teacher_view.status_code == 200
    assert "SECRET_ACTUAL_5" in teacher_view.text

    # After release, student sees public output ONLY — NEVER hidden actual/error/input/expected.
    student_view = client.get(
        f"/submissions/{sub.id}",
        headers=auth_headers_for(student_user),
    )
    assert student_view.status_code == 200
    sv_text = student_view.text
    assert "SECRET_INPUT_42_58" not in sv_text
    assert "SECRET_EXPECTED_100" not in sv_text
    assert "SECRET_ACTUAL_5" not in sv_text
    assert "SECRET_ERR_TRACE" not in sv_text
    assert len(student_view.json()["test_results"]) == 2

    # Teacher overrides marks.
    override_res = client.patch(
        f"/submissions/{sub.id}/override",
        headers=auth_headers_for(teacher_user),
        json={"override_score": 40.0, "override_reason": "Partial credit for approach"},
    )
    assert override_res.status_code == 200
    assert override_res.json()["score"] == 40.0


def test_scoring_modes_and_ai_failure_does_not_block_execution(
    db_session, teacher_user, student_user
):
    problem, public_tc, hidden_tc = _setup_problem_with_cases(
        db_session,
        teacher_user,
        scoring_mode=ScoringMode.ALL_OR_NOTHING,
        execution_weight=0.8,
        ai_weight=0.2,
    )

    assert calculate_execution_score(problem, [(public_tc, True), (hidden_tc, False)]) == 0.0
    assert calculate_execution_score(problem, [(public_tc, True), (hidden_tc, True)]) == 100.0
    assert calculate_final_score(
        problem=problem, execution_score=100.0, ai_score=50.0
    ) == 90.0

    sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="a,b=map(int,input().split());print(a+b)",
        status=SubmissionStatus.QUEUED,
        verdict=SubmissionVerdict.PENDING,
        max_score=100.0,
    )
    db_session.add(sub)
    db_session.commit()

    # Verify AI context never contains hidden inputs/outputs or reference solutions.
    ctx = build_sanitized_ai_context(sub, problem)
    ctx_dump = ctx.model_dump_json()
    assert "SECRET_INPUT_42_58" not in ctx_dump
    assert "SECRET_EXPECTED_100" not in ctx_dump

    # Even when AI provider throws an exception, code execution still completes as AC!
    processed = process_submission(
        db_session,
        sub.id,
        execution_provider=FakeExecutionProvider(
            lambda _req: ExecutionResult(
                verdict=SubmissionVerdict.AC,
                stdout="5",
                execution_time_ms=10,
                memory_used_kb=5000,
            )
        ),
        ai_provider=BrokenAIProvider(),
        run_ai=True,
    )
    assert processed.status == SubmissionStatus.COMPLETED
    assert processed.verdict == SubmissionVerdict.AC
    assert processed.execution_score == 100.0
    assert processed.score == 100.0
    assert processed.ai_evaluation.status == AIEvaluationStatus.FAILED


def test_sample_run_executes_only_public_test_cases(
    client, db_session, teacher_user, student_user, monkeypatch
):
    problem, public_tc, _hidden_tc = _setup_problem_with_cases(db_session, teacher_user)
    seen_stdins: list[str] = []

    def fake_handler(req: ExecutionRequest) -> ExecutionResult:
        seen_stdins.append(req.stdin)
        return ExecutionResult(
            verdict=SubmissionVerdict.AC,
            stdout="5",
            execution_time_ms=12,
            memory_used_kb=4000,
        )

    monkeypatch.setattr(
        "app.api.submissions.get_execution_provider",
        lambda: FakeExecutionProvider(fake_handler),
    )

    res = client.post(
        f"/submissions/problems/{problem.id}/run",
        headers=auth_headers_for(student_user),
        json={
            "language": "python",
            "source_code": "a,b=map(int,input().split())\nprint(a+b)",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["verdict"] == "AC"
    assert data["total_test_cases"] == 1
    assert data["passed_test_cases"] == 1
    assert len(data["results"]) == 1
    assert data["results"][0]["test_case_id"] == public_tc.id
    assert seen_stdins == ["2 3"]
    assert "SECRET_INPUT_42_58" not in res.text


def test_sample_run_aggregates_verdict_by_severity(
    client, db_session, teacher_user, student_user, monkeypatch
):
    problem, _pub1, _hid = _setup_problem_with_cases(db_session, teacher_user)
    pub2 = TestCase(
        problem_id=problem.id,
        input_data="10 20",
        expected_output="30",
        is_hidden=False,
        points=25,
        order_index=1,
        approval_status=TestCaseApprovalStatus.APPROVED,
    )
    db_session.add(pub2)
    db_session.commit()

    def handler(req: ExecutionRequest) -> ExecutionResult:
        if req.stdin == "2 3":
            return ExecutionResult(verdict=SubmissionVerdict.WA, stdout="0")
        return ExecutionResult(verdict=SubmissionVerdict.TLE, stdout="")

    monkeypatch.setattr(
        "app.api.submissions.get_execution_provider",
        lambda: FakeExecutionProvider(handler),
    )

    res = client.post(
        f"/submissions/problems/{problem.id}/run",
        headers=auth_headers_for(student_user),
        json={"language": "python", "source_code": "print(0)"},
    )
    assert res.status_code == 200
    assert res.json()["verdict"] == "TLE"


def test_atomic_submission_claim_and_crash_recovery(
    db_session, teacher_user, student_user
):
    problem, _, _ = _setup_problem_with_cases(db_session, teacher_user)
    sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print(input())",
        status=SubmissionStatus.QUEUED,
        verdict=SubmissionVerdict.PENDING,
        max_score=100.0,
    )
    db_session.add(sub)
    db_session.commit()

    calls = 0

    def counting_handler(_req: ExecutionRequest) -> ExecutionResult:
        nonlocal calls
        calls += 1
        return ExecutionResult(verdict=SubmissionVerdict.AC, stdout="5")

    first = process_submission(
        db_session,
        sub.id,
        execution_provider=FakeExecutionProvider(counting_handler),
        run_ai=False,
    )
    assert first.status == SubmissionStatus.COMPLETED
    first_calls = calls
    assert first_calls == 2

    # Second claim on already-completed submission does not re-execute.
    second = process_submission(
        db_session,
        sub.id,
        execution_provider=FakeExecutionProvider(counting_handler),
        run_ai=False,
    )
    assert second.status == SubmissionStatus.COMPLETED
    assert calls == first_calls

    # Crash inside provider marks FAILED/IE instead of leaving RUNNING.
    crashed_sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print(1)",
        status=SubmissionStatus.QUEUED,
        verdict=SubmissionVerdict.PENDING,
        max_score=100.0,
    )
    db_session.add(crashed_sub)
    db_session.commit()

    def exploding_handler(_req: ExecutionRequest) -> ExecutionResult:
        raise RuntimeError("boom")

    recovered = process_submission(
        db_session,
        crashed_sub.id,
        execution_provider=FakeExecutionProvider(exploding_handler),
        run_ai=False,
    )
    assert recovered.status == SubmissionStatus.FAILED
    assert recovered.verdict == SubmissionVerdict.IE


def test_execution_factory_rejects_unsupported_and_judge0_malformed_payload(
    monkeypatch,
):
    monkeypatch.setattr(settings, "EXECUTION_PROVIDER", "docker")
    with pytest.raises(ValueError, match="not supported"):
        get_execution_provider()

    monkeypatch.setattr(settings, "EXECUTION_PROVIDER", "unknown_runner")
    with pytest.raises(ValueError, match="Unsupported EXECUTION_PROVIDER"):
        get_execution_provider()

    monkeypatch.setattr(settings, "EXECUTION_PROVIDER", "judge0")
    provider = get_execution_provider()
    assert provider.provider_name == "judge0"

    req = ExecutionRequest(
        source_code="print(1)",
        language=ProgrammingLanguage.PYTHON,
        stdin="",
        expected_output="1",
        time_limit_ms=1000,
        memory_limit_kb=65536,
        output_limit_kb=1024,
    )
    malformed = provider._map_judge0_response(["bad"], req)  # type: ignore[arg-type]
    assert malformed.verdict == SubmissionVerdict.IE

    weird_nums = provider._map_judge0_response(
        {"status": {"id": 3}, "time": "not-a-float", "memory": "bad"},
        req,
    )
    assert weird_nums.verdict == SubmissionVerdict.AC
    assert weird_nums.execution_time_ms is None
    assert weird_nums.memory_used_kb is None


def test_ai_evaluate_rejects_queued_and_rubric_validation_and_rate_limit(
    client, db_session, teacher_user, student_user, monkeypatch
):
    problem, _, _ = _setup_problem_with_cases(db_session, teacher_user)
    queued_sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print(1)",
        status=SubmissionStatus.QUEUED,
        verdict=SubmissionVerdict.PENDING,
        max_score=100.0,
    )
    db_session.add(queued_sub)
    db_session.commit()

    res = client.post(
        f"/submissions/{queued_sub.id}/ai-evaluate",
        headers=auth_headers_for(student_user),
    )
    assert res.status_code == 409

    with pytest.raises(ValidationError):
        AIEvaluationPayload(
            overall_score=80.0,
            rubric_scores={"correctness": 120.0},
            feedback_summary="Invalid rubric score",
        )

    monkeypatch.setattr(
        "app.api.submissions.queue_client.check_rate_limit",
        lambda *_args, **_kwargs: False,
    )
    limited = client.post(
        "/submissions/",
        headers=auth_headers_for(student_user),
        json={
            "problem_id": problem.id,
            "language": "python",
            "source_code": "print(1)",
        },
    )
    assert limited.status_code == 429

    # AI evaluation endpoint also enforces rate limiting.
    completed_sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print(1)",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.AC,
        max_score=100.0,
        is_released=True,
    )
    db_session.add(completed_sub)
    db_session.commit()

    ai_limited = client.post(
        f"/submissions/{completed_sub.id}/ai-evaluate",
        headers=auth_headers_for(student_user),
    )
    assert ai_limited.status_code == 429


def test_release_revoke_audit_and_override_max_score_validation(
    client, db_session, teacher_user, student_user
):
    problem, _, _ = _setup_problem_with_cases(db_session, teacher_user)
    sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print(5)",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.AC,
        score=100.0,
        execution_score=100.0,
        max_score=100.0,
        is_released=False,
    )
    db_session.add(sub)
    db_session.commit()

    # Override exceeding max_score is rejected.
    bad_override = client.patch(
        f"/submissions/{sub.id}/override",
        headers=auth_headers_for(teacher_user),
        json={"override_score": 150.0, "override_reason": "Too high"},
    )
    assert bad_override.status_code == 422

    # Release sets released_by and released_at; revoke clears both.
    rel = client.patch(
        f"/submissions/{sub.id}/release",
        headers=auth_headers_for(teacher_user),
        json={"is_released": True},
    )
    assert rel.status_code == 200
    db_session.refresh(sub)
    assert sub.is_released is True
    assert sub.released_by == teacher_user.id
    assert sub.released_at is not None

    rev = client.patch(
        f"/submissions/{sub.id}/release",
        headers=auth_headers_for(teacher_user),
        json={"is_released": False},
    )
    assert rev.status_code == 200
    db_session.refresh(sub)
    assert sub.is_released is False
    assert sub.released_by is None
    assert sub.released_at is None


def test_ai_validation_nan_rubric_and_preserve_completed_on_failure(
    db_session, teacher_user, student_user
):
    from app.ai import run_ai_evaluation

    with pytest.raises(ValidationError):
        AIEvaluationPayload(
            overall_score=float("nan"),
            rubric_scores={"correctness": 90.0},
            feedback_summary="NaN overall score",
        )

    with pytest.raises(ValidationError):
        AIEvaluationPayload(
            overall_score=80.0,
            rubric_scores={"unknown_metric": 90.0},
            feedback_summary="Invalid rubric key",
        )

    problem, _, _ = _setup_problem_with_cases(db_session, teacher_user)
    with pytest.raises(ValueError, match="finite"):
        calculate_final_score(
            problem=problem,
            execution_score=float("nan"),
            ai_score=50.0,
        )

    sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="a,b=map(int,input().split());print(a+b)",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.AC,
        score=100.0,
        execution_score=100.0,
        max_score=100.0,
    )
    db_session.add(sub)
    db_session.commit()

    # First run succeeds.
    first_eval = run_ai_evaluation(
        db_session,
        submission=sub,
        problem=problem,
        ai_provider=SafeFallbackAIProvider(),
    )
    db_session.commit()
    assert first_eval.status == AIEvaluationStatus.COMPLETED
    saved_score = first_eval.overall_score
    assert saved_score is not None

    # Subsequent failure does NOT overwrite the valid COMPLETED evaluation.
    second_eval = run_ai_evaluation(
        db_session,
        submission=sub,
        problem=problem,
        ai_provider=BrokenAIProvider(),
    )
    db_session.commit()
    assert second_eval.status == AIEvaluationStatus.COMPLETED
    assert second_eval.overall_score == saved_score


def test_worker_heartbeat_lease_recovery(db_session, teacher_user, student_user):
    from datetime import UTC, datetime, timedelta

    from app.worker import recover_stale_running_submissions

    problem, _, _ = _setup_problem_with_cases(db_session, teacher_user)
    old_created = datetime.now(UTC) - timedelta(minutes=15)

    # Actively running submission with recent heartbeat must NOT be reset even if created_at is old.
    active_sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print(1)",
        status=SubmissionStatus.RUNNING,
        verdict=SubmissionVerdict.PENDING,
        max_score=100.0,
        created_at=old_created,
        started_at=datetime.now(UTC) - timedelta(seconds=10),
        heartbeat_at=datetime.now(UTC) - timedelta(seconds=2),
    )
    # Crashed submission with expired heartbeat MUST be recovered to QUEUED.
    crashed_sub = Submission(
        user_id=student_user.id,
        problem_id=problem.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print(2)",
        status=SubmissionStatus.RUNNING,
        verdict=SubmissionVerdict.PENDING,
        max_score=100.0,
        created_at=old_created,
        started_at=old_created,
        heartbeat_at=old_created,
    )
    db_session.add_all([active_sub, crashed_sub])
    db_session.commit()

    recovered_count = recover_stale_running_submissions(db_session, lease_minutes=5)
    assert recovered_count >= 1
    db_session.refresh(active_sub)
    db_session.refresh(crashed_sub)
    assert active_sub.status == SubmissionStatus.RUNNING
    assert crashed_sub.status == SubmissionStatus.QUEUED
