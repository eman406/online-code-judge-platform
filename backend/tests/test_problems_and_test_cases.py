import uuid

from app.models import TestCase, TestCaseApprovalStatus, TestCaseSource, UserRole
from tests.conftest import auth_headers_for


def _create_sample_problem(client, user, *, is_published: bool = False):
    suffix = uuid.uuid4().hex[:8]
    return client.post(
        "/problems/",
        headers=auth_headers_for(user),
        json={
            "title": f"Sample Problem {suffix}",
            "slug": f"sample-problem-{suffix}",
            "description": "Compute the sum of an input array accurately.",
            "difficulty": "easy",
            "constraints": "1 <= n <= 1000",
            "examples": [{"input": "1 2", "output": "3", "explanation": "1+2=3"}],
            "time_limit_ms": 1500,
            "memory_limit_kb": 131072,
            "max_score": 100,
            "supported_languages": ["python", "cpp", "java"],
            "reference_solutions": {"python": "print(sum(map(int, input().split())))"},
            "is_published": is_published,
        },
    )


def test_problem_crud_ownership_and_publish_controls(
    client, create_user, admin_user, teacher_user, student_user
):
    other_teacher = create_user(role=UserRole.TEACHER)

    # Student cannot create problems.
    forbidden_create = _create_sample_problem(client, student_user)
    assert forbidden_create.status_code == 403

    # Teacher creates draft problem.
    create_res = _create_sample_problem(client, teacher_user, is_published=False)
    assert create_res.status_code == 201
    problem = create_res.json()
    problem_id = problem["id"]
    assert problem["is_published"] is False
    assert "reference_solutions" in problem

    # Student cannot see unpublished problem in list or detail.
    student_list = client.get("/problems/", headers=auth_headers_for(student_user))
    assert student_list.status_code == 200
    assert all(p["id"] != problem_id for p in student_list.json()["items"])

    student_detail = client.get(
        f"/problems/{problem_id}",
        headers=auth_headers_for(student_user),
    )
    assert student_detail.status_code == 404

    # Other teacher cannot edit or publish someone else's problem.
    other_update = client.put(
        f"/problems/{problem_id}",
        headers=auth_headers_for(other_teacher),
        json={"title": "Hijacked Title"},
    )
    assert other_update.status_code == 403

    other_publish = client.post(
        f"/problems/{problem_id}/publish",
        headers=auth_headers_for(other_teacher),
    )
    assert other_publish.status_code == 403

    # Owner teacher publishes problem; student can now view it without reference_solutions.
    pub_res = client.post(
        f"/problems/{problem_id}/publish",
        headers=auth_headers_for(teacher_user),
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["is_published"] is True

    student_pub_detail = client.get(
        f"/problems/{problem_id}",
        headers=auth_headers_for(student_user),
    )
    assert student_pub_detail.status_code == 200
    detail_data = student_pub_detail.json()
    assert "reference_solutions" not in detail_data

    # Admin can update and unpublish any problem.
    admin_update = client.put(
        f"/problems/{problem_id}",
        headers=auth_headers_for(admin_user),
        json={"difficulty": "medium"},
    )
    assert admin_update.status_code == 200
    assert admin_update.json()["difficulty"] == "medium"

    unpub_res = client.post(
        f"/problems/{problem_id}/unpublish",
        headers=auth_headers_for(admin_user),
    )
    assert unpub_res.status_code == 200
    assert unpub_res.json()["is_published"] is False

    # Owner teacher deletes problem.
    del_res = client.delete(
        f"/problems/{problem_id}",
        headers=auth_headers_for(teacher_user),
    )
    assert del_res.status_code == 200


def test_test_case_management_and_hidden_test_leakage_prevention(
    client, db_session, create_user, teacher_user, student_user
):
    other_teacher = create_user(role=UserRole.TEACHER)
    prob_res = _create_sample_problem(client, teacher_user, is_published=True)
    assert prob_res.status_code == 201
    problem_id = prob_res.json()["id"]

    # Create 1 public and 1 hidden test case.
    pub_tc = client.post(
        f"/problems/{problem_id}/test-cases",
        headers=auth_headers_for(teacher_user),
        json={
            "input_data": "PUBLIC_IN_123",
            "expected_output": "PUBLIC_OUT_123",
            "is_hidden": False,
            "points": 20,
            "order_index": 0,
        },
    )
    assert pub_tc.status_code == 201

    hidden_tc = client.post(
        f"/problems/{problem_id}/test-cases",
        headers=auth_headers_for(teacher_user),
        json={
            "input_data": "SECRET_HIDDEN_INPUT_999",
            "expected_output": "SECRET_HIDDEN_OUTPUT_999",
            "is_hidden": True,
            "points": 80,
            "order_index": 1,
        },
    )
    assert hidden_tc.status_code == 201
    hidden_id = hidden_tc.json()["id"]

    # Pending AI-generated public test case must NOT be shown to students until approved.
    pending_tc = TestCase(
        problem_id=problem_id,
        input_data="PENDING_INPUT_XYZ",
        expected_output="PENDING_OUTPUT_XYZ",
        is_hidden=False,
        points=10,
        order_index=2,
        source=TestCaseSource.AI_GENERATED,
        approval_status=TestCaseApprovalStatus.PENDING,
    )
    db_session.add(pending_tc)
    db_session.commit()

    # Student only sees approved public test cases (no hidden, no pending).
    student_cases = client.get(
        f"/problems/{problem_id}/test-cases",
        headers=auth_headers_for(student_user),
    )
    assert student_cases.status_code == 200
    body_text = student_cases.text
    assert "PUBLIC_IN_123" in body_text
    assert "SECRET_HIDDEN_INPUT_999" not in body_text
    assert "SECRET_HIDDEN_OUTPUT_999" not in body_text
    assert "PENDING_INPUT_XYZ" not in body_text

    # Problem detail for student also excludes hidden test data.
    student_problem = client.get(
        f"/problems/{problem_id}",
        headers=auth_headers_for(student_user),
    )
    assert student_problem.status_code == 200
    assert "SECRET_HIDDEN_INPUT_999" not in student_problem.text
    assert "SECRET_HIDDEN_OUTPUT_999" not in student_problem.text

    # Non-owner teacher cannot see hidden test cases or modify them.
    other_cases = client.get(
        f"/problems/{problem_id}/test-cases",
        headers=auth_headers_for(other_teacher),
    )
    assert other_cases.status_code == 200
    assert "SECRET_HIDDEN_INPUT_999" not in other_cases.text

    forbidden_edit = client.put(
        f"/test-cases/{hidden_id}",
        headers=auth_headers_for(other_teacher),
        json={"points": 50},
    )
    assert forbidden_edit.status_code == 403

    # Owner teacher can see all test cases and approve the pending one.
    owner_cases = client.get(
        f"/problems/{problem_id}/test-cases",
        headers=auth_headers_for(teacher_user),
    )
    assert owner_cases.status_code == 200
    assert len(owner_cases.json()) == 3
    assert "SECRET_HIDDEN_INPUT_999" in owner_cases.text

    review_res = client.patch(
        f"/test-cases/{pending_tc.id}/review",
        headers=auth_headers_for(teacher_user),
        json={"approval_status": "approved", "explanation": "Verified edge case"},
    )
    assert review_res.status_code == 200
    assert review_res.json()["approval_status"] == "approved"

    # Delete hidden test case.
    del_tc = client.delete(
        f"/test-cases/{hidden_id}",
        headers=auth_headers_for(teacher_user),
    )
    assert del_tc.status_code == 200


def test_problem_default_languages_and_test_case_pagination(
    client, teacher_user
):
    suffix = uuid.uuid4().hex[:8]
    p_res = client.post(
        "/problems/",
        headers=auth_headers_for(teacher_user),
        json={
            "title": f"Default Langs {suffix}",
            "description": "Verify all four languages are enabled by default.",
        },
    )
    assert p_res.status_code == 201
    problem_id = p_res.json()["id"]
    assert set(p_res.json()["supported_languages"]) == {
        "python",
        "cpp",
        "java",
        "javascript",
    }

    for i in range(4):
        client.post(
            f"/problems/{problem_id}/test-cases",
            headers=auth_headers_for(teacher_user),
            json={
                "input_data": str(i),
                "expected_output": str(i),
                "is_hidden": False,
                "order_index": i,
            },
        )

    page = client.get(
        f"/problems/{problem_id}/test-cases?skip=1&limit=2",
        headers=auth_headers_for(teacher_user),
    )
    assert page.status_code == 200
    assert len(page.json()) == 2
    assert [tc["order_index"] for tc in page.json()] == [1, 2]

    # ProblemUpdate deduplicates languages and rejects invalid language keys or blank descriptions.
    updated = client.put(
        f"/problems/{problem_id}",
        headers=auth_headers_for(teacher_user),
        json={"supported_languages": ["python", "python", "javascript"]},
    )
    assert updated.status_code == 200
    assert updated.json()["supported_languages"] == ["python", "javascript"]

    bad_desc = client.put(
        f"/problems/{problem_id}",
        headers=auth_headers_for(teacher_user),
        json={"description": "            "},
    )
    assert bad_desc.status_code == 422

    bad_lang_map = client.put(
        f"/problems/{problem_id}",
        headers=auth_headers_for(teacher_user),
        json={"starter_code": {"ruby": "puts 1"}},
    )
    assert bad_lang_map.status_code == 422


def test_problem_and_test_case_deletion_preserves_submission_history(
    client, db_session, teacher_user, student_user
):
    from app.models import (
        Problem,
        ProgrammingLanguage,
        Submission,
        SubmissionStatus,
        SubmissionTestResult,
        SubmissionVerdict,
    )

    prob_res = _create_sample_problem(client, teacher_user, is_published=True)
    assert prob_res.status_code == 201
    problem_id = prob_res.json()["id"]

    tc_res = client.post(
        f"/problems/{problem_id}/test-cases",
        headers=auth_headers_for(teacher_user),
        json={
            "input_data": "SECRET_IN",
            "expected_output": "SECRET_OUT",
            "is_hidden": True,
            "points": 50,
            "order_index": 0,
        },
    )
    assert tc_res.status_code == 201
    tc_id = tc_res.json()["id"]

    sub = Submission(
        user_id=student_user.id,
        problem_id=problem_id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print('SECRET_OUT')",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.AC,
        score=100.0,
        execution_score=100.0,
        max_score=100.0,
        is_released=True,
    )
    db_session.add(sub)
    db_session.flush()
    str_row = SubmissionTestResult(
        submission_id=sub.id,
        test_case_id=tc_id,
        snapshot_is_hidden=True,
        snapshot_points=50,
        snapshot_order_index=0,
        passed=True,
        verdict=SubmissionVerdict.AC,
        actual_output="SECRET_ACTUAL_OUT",
    )
    db_session.add(str_row)
    db_session.commit()

    # Deleting the test case preserves historical SubmissionTestResult and hidden protection.
    del_tc = client.delete(
        f"/test-cases/{tc_id}",
        headers=auth_headers_for(teacher_user),
    )
    assert del_tc.status_code == 200
    db_session.expire_all()
    preserved_res = (
        db_session.query(SubmissionTestResult)
        .filter(SubmissionTestResult.id == str_row.id)
        .first()
    )
    assert preserved_res is not None
    assert preserved_res.test_case_id is None
    assert preserved_res.snapshot_is_hidden is True
    assert preserved_res.snapshot_points == 50

    student_detail = client.get(
        f"/submissions/{sub.id}",
        headers=auth_headers_for(student_user),
    )
    assert student_detail.status_code == 200
    assert "SECRET_ACTUAL_OUT" not in student_detail.text

    # Deleting the problem archives it instead of deleting historical submissions.
    del_prob = client.delete(
        f"/problems/{problem_id}",
        headers=auth_headers_for(teacher_user),
    )
    assert del_prob.status_code == 200
    assert del_prob.json()["archived"] is True

    db_session.expire_all()
    archived_prob = db_session.query(Problem).filter(Problem.id == problem_id).first()
    assert archived_prob is not None
    assert archived_prob.is_archived is True
    assert archived_prob.is_published is False
    assert db_session.query(Submission).filter(Submission.id == sub.id).first() is not None

    # Archived problem is hidden from student list/detail.
    assert (
        client.get(
            f"/problems/{problem_id}",
            headers=auth_headers_for(student_user),
        ).status_code
        == 404
    )
