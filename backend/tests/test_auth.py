import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import settings
from app.core.security import ALGORITHM
from tests.conftest import auth_headers_for


def test_register_normalizes_uppercase_email(client):
    suffix = uuid.uuid4().hex[:8]
    raw_email = f"  Student.{suffix}@Example.COM "

    response = client.post(
        "/auth/register",
        json={
            "full_name": "  Alice Student  ",
            "email": raw_email.strip(),
            "password": "Password123!",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["email"] == f"student.{suffix}@example.com"
    assert data["full_name"] == "Alice Student"
    assert data["role"] == "student"
    assert data["is_active"] is True
    assert data["is_verified"] is False


def test_register_duplicate_email_case_insensitive_rejected(client):
    suffix = uuid.uuid4().hex[:8]
    first_email = f"Dup.{suffix}@Example.com"
    second_email = f"dup.{suffix}@example.com"

    first = client.post(
        "/auth/register",
        json={
            "full_name": "First User",
            "email": first_email,
            "password": "Password123!",
        },
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/auth/register",
        json={
            "full_name": "Second User",
            "email": second_email,
            "password": "Password123!",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "Email is already registered"


def test_login_after_email_normalization(client):
    suffix = uuid.uuid4().hex[:8]
    mixed_email = f"Login.{suffix}@Example.COM"

    reg = client.post(
        "/auth/register",
        json={
            "full_name": "Login Tester",
            "email": mixed_email,
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201

    login_lower = client.post(
        "/auth/login",
        json={
            "email": mixed_email.lower(),
            "password": "Password123!",
        },
    )
    assert login_lower.status_code == 200
    body = login_lower.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]

    login_upper = client.post(
        "/auth/login",
        json={
            "email": mixed_email.upper(),
            "password": "Password123!",
        },
    )
    assert login_upper.status_code == 200


def test_login_invalid_password_and_unknown_email(client, student_user):
    bad_pw = client.post(
        "/auth/login",
        json={"email": student_user.email, "password": "WrongPassword!"},
    )
    assert bad_pw.status_code == 401

    unknown = client.post(
        "/auth/login",
        json={"email": f"missing.{uuid.uuid4().hex[:8]}@example.com", "password": "Password123!"},
    )
    assert unknown.status_code == 401


def test_login_inactive_user_forbidden(client, create_user):
    inactive = create_user(is_active=False, password="Password123!")

    response = client.post(
        "/auth/login",
        json={"email": inactive.email, "password": "Password123!"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Account is inactive"


def test_get_my_profile_and_reject_non_access_token(client, student_user):
    me_response = client.get("/auth/me", headers=auth_headers_for(student_user))
    assert me_response.status_code == 200
    assert me_response.json()["email"] == student_user.email

    wrong_type_token = jwt.encode(
        {
            "sub": str(student_user.id),
            "type": "password_reset",
            "exp": datetime.now(UTC) + timedelta(minutes=10),
        },
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )
    rejected = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {wrong_type_token}"},
    )
    assert rejected.status_code == 401
