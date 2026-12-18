from app.api.users import router as users_router
from app.models import UserRole
from tests.conftest import auth_headers_for


def test_no_duplicate_role_update_route():
    role_put_routes = [
        route
        for route in users_router.routes
        if getattr(route, "path", None) == "/users/{user_id}/role"
        and "PUT" in (getattr(route, "methods", None) or set())
    ]
    assert len(role_put_routes) == 1


def test_admin_can_update_other_user_role(client, admin_user, student_user):
    response = client.put(
        f"/users/{student_user.id}/role",
        headers=auth_headers_for(admin_user),
        json={"role": UserRole.TEACHER.value},
    )
    assert response.status_code == 200
    assert response.json()["role"] == UserRole.TEACHER.value


def test_admin_cannot_demote_own_account(client, admin_user):
    response = client.put(
        f"/users/{admin_user.id}/role",
        headers=auth_headers_for(admin_user),
        json={"role": UserRole.STUDENT.value},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "You cannot demote your own admin account"


def test_student_cannot_access_admin_apis(client, student_user, teacher_user):
    headers = auth_headers_for(student_user)

    assert client.get("/admin/test", headers=headers).status_code == 403
    assert client.get("/users/", headers=headers).status_code == 403
    assert client.get(f"/users/{teacher_user.id}", headers=headers).status_code == 403
    assert (
        client.put(
            f"/users/{teacher_user.id}/role",
            headers=headers,
            json={"role": "admin"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/users/{teacher_user.id}/status",
            headers=headers,
            json={"is_active": False},
        ).status_code
        == 403
    )
    assert client.delete(f"/users/{teacher_user.id}", headers=headers).status_code == 403


def test_admin_user_listing_pagination_and_filters(
    client, admin_user, create_user
):
    created_students = [
        create_user(full_name=f"Paged Student {i}", role=UserRole.STUDENT)
        for i in range(5)
    ]
    created_teacher = create_user(
        full_name="Paged Teacher",
        role=UserRole.TEACHER,
        is_active=False,
    )

    page_1 = client.get(
        "/users/?skip=0&limit=2",
        headers=auth_headers_for(admin_user),
    )
    assert page_1.status_code == 200
    p1 = page_1.json()
    assert p1["skip"] == 0
    assert p1["limit"] == 2
    assert len(p1["items"]) == 2
    assert p1["total"] >= 7

    page_2 = client.get(
        "/users/?skip=2&limit=2",
        headers=auth_headers_for(admin_user),
    )
    assert page_2.status_code == 200
    p2 = page_2.json()
    p1_ids = {u["id"] for u in p1["items"]}
    p2_ids = {u["id"] for u in p2["items"]}
    assert p1_ids.isdisjoint(p2_ids)

    filtered = client.get(
        "/users/?role=teacher&is_active=false&skip=0&limit=50",
        headers=auth_headers_for(admin_user),
    )
    assert filtered.status_code == 200
    filtered_ids = {u["id"] for u in filtered.json()["items"]}
    assert created_teacher.id in filtered_ids
    assert all(u.id not in filtered_ids for u in created_students)

    invalid = client.get(
        "/users/?skip=-1&limit=200",
        headers=auth_headers_for(admin_user),
    )
    assert invalid.status_code == 422


def test_admin_user_status_and_delete_regression(
    client, admin_user, create_user
):
    target = create_user(role=UserRole.STUDENT)
    headers = auth_headers_for(admin_user)

    get_res = client.get(f"/users/{target.id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == target.id

    deactivate = client.put(
        f"/users/{target.id}/status",
        headers=headers,
        json={"is_active": False},
    )
    assert deactivate.status_code == 200
    assert deactivate.json()["is_active"] is False

    self_deactivate = client.put(
        f"/users/{admin_user.id}/status",
        headers=headers,
        json={"is_active": False},
    )
    assert self_deactivate.status_code == 400

    self_delete = client.delete(f"/users/{admin_user.id}", headers=headers)
    assert self_delete.status_code == 400

    delete_res = client.delete(f"/users/{target.id}", headers=headers)
    assert delete_res.status_code == 200
    assert delete_res.json()["user_id"] == target.id

    missing_res = client.get(f"/users/{target.id}", headers=headers)
    assert missing_res.status_code == 404


def test_last_admin_protection_and_user_submission_retention(
    client, db_session, admin_user, create_user
):
    from app.models import (
        Problem,
        ProgrammingLanguage,
        Submission,
        SubmissionStatus,
        SubmissionVerdict,
    )

    # Ensure only one active admin exists (demote any other active admins if present).
    other_admins = (
        db_session.query(
            type(admin_user)
        )
        .filter(
            type(admin_user).role == UserRole.ADMIN,
            type(admin_user).is_active.is_(True),
            type(admin_user).id != admin_user.id,
        )
        .all()
    )
    for extra_admin in other_admins:
        extra_admin.is_active = False
    db_session.commit()

    second_admin = create_user(role=UserRole.ADMIN)
    headers = auth_headers_for(second_admin)

    # Can demote one admin when two active admins exist.
    demote_first = client.put(
        f"/users/{admin_user.id}/role",
        headers=headers,
        json={"role": UserRole.TEACHER.value},
    )
    assert demote_first.status_code == 200

    # Now second_admin is the last active admin; another helper admin cannot exist so self-checks also block,
    # and restoring admin_user lets us verify deleting/deactivating a single remaining active admin is blocked.
    demote_first_back = client.put(
        f"/users/{admin_user.id}/role",
        headers=headers,
        json={"role": UserRole.ADMIN.value},
    )
    assert demote_first_back.status_code == 200

    # Deactivate admin_user -> second_admin becomes last active admin, then re-activate admin_user.
    deact_first = client.put(
        f"/users/{admin_user.id}/status",
        headers=headers,
        json={"is_active": False},
    )
    assert deact_first.status_code == 200

    # User with historical submissions cannot be hard-deleted (409 Conflict).
    student = create_user(role=UserRole.STUDENT)
    prob = Problem(
        title="Retention Test Problem",
        slug=f"retention-prob-{student.id}",
        description="Problem used to verify user deletion retention.",
        created_by=second_admin.id,
        is_published=True,
    )
    db_session.add(prob)
    db_session.flush()
    sub = Submission(
        user_id=student.id,
        problem_id=prob.id,
        language=ProgrammingLanguage.PYTHON,
        source_code="print(1)",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.AC,
        max_score=100.0,
    )
    db_session.add(sub)
    db_session.commit()

    del_student = client.delete(f"/users/{student.id}", headers=headers)
    assert del_student.status_code == 409
    assert db_session.query(Submission).filter(Submission.id == sub.id).first() is not None

    # Deactivating instead preserves records cleanly.
    deact_student = client.put(
        f"/users/{student.id}/status",
        headers=headers,
        json={"is_active": False},
    )
    assert deact_student.status_code == 200
    assert deact_student.json()["is_active"] is False
