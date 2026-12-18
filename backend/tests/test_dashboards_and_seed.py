from pathlib import Path

import yaml

from app.db.seed import seed_database
from app.models import Problem, Submission, TestCase, User, UserRole
from tests.conftest import auth_headers_for


def test_dashboard_permissions_and_stats(
    client, admin_user, teacher_user, student_user
):
    # Role authorization checks
    assert (
        client.get(
            "/dashboard/teacher", headers=auth_headers_for(student_user)
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/dashboard/admin", headers=auth_headers_for(student_user)
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/dashboard/admin", headers=auth_headers_for(teacher_user)
        ).status_code
        == 403
    )

    student_dash = client.get(
        "/dashboard/student", headers=auth_headers_for(student_user)
    )
    assert student_dash.status_code == 200
    assert "total_published_problems" in student_dash.json()

    teacher_dash = client.get(
        "/dashboard/teacher", headers=auth_headers_for(teacher_user)
    )
    assert teacher_dash.status_code == 200
    assert "pending_test_case_approvals" in teacher_dash.json()

    admin_dash = client.get(
        "/dashboard/admin", headers=auth_headers_for(admin_user)
    )
    assert admin_dash.status_code == 200
    admin_body = admin_dash.json()
    assert admin_body["total_users"] >= 3
    assert "execution_queue" in admin_body


def test_seed_database_requirements_and_idempotency(db_session):
    seed_database(db_session)

    assert db_session.query(User).filter(User.role == UserRole.ADMIN).count() >= 1
    assert db_session.query(User).filter(User.role == UserRole.TEACHER).count() >= 2
    assert db_session.query(User).filter(User.role == UserRole.STUDENT).count() >= 10

    problems = db_session.query(Problem).all()
    assert len(problems) >= 10
    for problem in problems:
        public_count = (
            db_session.query(TestCase)
            .filter(TestCase.problem_id == problem.id, TestCase.is_hidden.is_(False))
            .count()
        )
        hidden_count = (
            db_session.query(TestCase)
            .filter(TestCase.problem_id == problem.id, TestCase.is_hidden.is_(True))
            .count()
        )
        if problem.slug in {
            "sum-of-two-integers",
            "even-or-odd",
            "maximum-of-array",
            "palindrome-check",
            "fibonacci-number",
            "binary-search-target",
            "valid-parentheses",
            "two-sum-indices",
            "count-primes-below-n",
            "longest-increasing-subsequence-length",
        }:
            assert public_count >= 2
            assert hidden_count >= 8
            assert "python" in problem.reference_solutions

    assert db_session.query(Submission).count() >= 5

    # Idempotency check: second run creates 0 duplicate entities.
    summary_2 = seed_database(db_session)
    assert summary_2["created_users"] == 0
    assert summary_2["created_problems"] == 0
    assert summary_2["created_test_cases"] == 0
    assert summary_2["created_submissions"] == 0


def test_docker_compose_yaml_services_valid():
    repo_root = Path(__file__).resolve().parents[2]
    compose_path = repo_root / "docker-compose.yml"
    compose_data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))

    services = compose_data.get("services", {})
    assert {"db", "redis", "mailpit", "backend", "worker"}.issubset(services.keys())
    assert "judge0-server" in services
    assert "judge0-worker" in services
