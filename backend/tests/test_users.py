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
