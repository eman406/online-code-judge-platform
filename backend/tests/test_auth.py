import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import settings
from app.core.security import ALGORITHM, generate_secure_token, hash_token
from app.models import AuthToken, AuthTokenType, User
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


def test_email_verification_single_use_and_expiry(
    client, db_session, monkeypatch
):
    sent_tokens: list[str] = []

    def fake_send_verification(*, to_email: str, full_name: str, raw_token: str) -> bool:
        sent_tokens.append(raw_token)
        return True

    monkeypatch.setattr(
        "app.api.auth.send_verification_email",
        fake_send_verification,
    )

    email = f"verify.{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/auth/register",
        json={
            "full_name": "Verify User",
            "email": email,
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["is_verified"] is False
    assert len(sent_tokens) == 1

    # Resend generates a new token and invalidates the old one.
    resend = client.post("/auth/resend-verification", json={"email": email})
    assert resend.status_code == 200
    assert len(sent_tokens) == 2

    old_res = client.post("/auth/verify-email", json={"token": sent_tokens[0]})
    assert old_res.status_code == 400

    verify_res = client.post("/auth/verify-email", json={"token": sent_tokens[1]})
    assert verify_res.status_code == 200
    assert verify_res.json()["message"] == "Email verified successfully"

    user = db_session.query(User).filter(User.email == email).first()
    db_session.refresh(user)
    assert user.is_verified is True

    # Single-use: reusing the token fails.
    reuse_res = client.post("/auth/verify-email", json={"token": sent_tokens[1]})
    assert reuse_res.status_code == 400

    # Expired token fails.
    expired_raw = generate_secure_token()
    db_session.add(
        AuthToken(
            user_id=user.id,
            token_hash=hash_token(expired_raw),
            token_type=AuthTokenType.EMAIL_VERIFICATION,
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )
    )
    db_session.commit()
    expired_res = client.post("/auth/verify-email", json={"token": expired_raw})
    assert expired_res.status_code == 400


def test_password_reset_flow_and_single_use(
    client, db_session, create_user, monkeypatch
):
    reset_tokens: list[str] = []

    def fake_send_reset(*, to_email: str, full_name: str, raw_token: str) -> bool:
        reset_tokens.append(raw_token)
        return True

    monkeypatch.setattr("app.api.auth.send_password_reset_email", fake_send_reset)

    user = create_user(password="OldPassword123!")

    # Unknown email returns same generic 200 without leaking existence.
    unknown_res = client.post(
        "/auth/forgot-password",
        json={"email": f"nobody.{uuid.uuid4().hex[:8]}@example.com"},
    )
    assert unknown_res.status_code == 200
    assert len(reset_tokens) == 0

    forgot_res = client.post("/auth/forgot-password", json={"email": user.email})
    assert forgot_res.status_code == 200
    assert len(reset_tokens) == 1

    reset_res = client.post(
        "/auth/reset-password",
        json={"token": reset_tokens[0], "new_password": "NewStrongPassword123!"},
    )
    assert reset_res.status_code == 200

    # Single-use rejection.
    reuse_res = client.post(
        "/auth/reset-password",
        json={"token": reset_tokens[0], "new_password": "AnotherPassword123!"},
    )
    assert reuse_res.status_code == 400

    # Old password fails, new password succeeds.
    old_login = client.post(
        "/auth/login",
        json={"email": user.email, "password": "OldPassword123!"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/auth/login",
        json={"email": user.email, "password": "NewStrongPassword123!"},
    )
    assert new_login.status_code == 200


def test_password_reset_revokes_existing_access_tokens_and_login_rate_limit(
    client, db_session, create_user, monkeypatch
):
    user = create_user(password="InitialPass123!")
    login_res = client.post(
        "/auth/login",
        json={"email": user.email, "password": "InitialPass123!"},
    )
    assert login_res.status_code == 200
    old_access_token = login_res.json()["access_token"]

    assert (
        client.get(
            "/auth/me", headers={"Authorization": f"Bearer {old_access_token}"}
        ).status_code
        == 200
    )

    reset_tokens: list[str] = []
    monkeypatch.setattr(
        "app.api.auth.send_password_reset_email",
        lambda *, to_email, full_name, raw_token: reset_tokens.append(raw_token) or True,
    )
    assert (
        client.post("/auth/forgot-password", json={"email": user.email}).status_code
        == 200
    )
    assert (
        client.post(
            "/auth/reset-password",
            json={"token": reset_tokens[0], "new_password": "UpdatedPass123!"},
        ).status_code
        == 200
    )

    # Prior access token is invalidated after password reset.
    assert (
        client.get(
            "/auth/me", headers={"Authorization": f"Bearer {old_access_token}"}
        ).status_code
        == 401
    )

    # Login rate limiting returns 429 when exceeded.
    monkeypatch.setattr(
        "app.api.auth.queue_client.check_rate_limit",
        lambda *_args, **_kwargs: False,
    )
    limited = client.post(
        "/auth/login",
        json={"email": user.email, "password": "UpdatedPass123!"},
    )
    assert limited.status_code == 429


def test_email_service_escaping_url_encoding_and_em_dash(monkeypatch):
    from app.services.email_service import (
        send_submission_notification_email,
        send_verification_email,
    )

    captured: list[dict[str, str | None]] = []

    def fake_send_email(*, to_email, subject, text_body, html_body=None):
        captured.append(
            {
                "to_email": to_email,
                "subject": subject,
                "text_body": text_body,
                "html_body": html_body,
            }
        )
        return True

    monkeypatch.setattr("app.services.email_service.send_email", fake_send_email)

    send_verification_email(
        to_email="user@example.com",
        full_name='<script>alert("x")</script>',
        raw_token="tok+with/chars=",
    )
    send_submission_notification_email(
        to_email="user@example.com",
        full_name="Alice",
        problem_title="<b>Two Sum</b>",
        verdict="AC",
        score=100.0,
        max_score=100.0,
    )

    assert len(captured) == 2
    assert "\u2014" in (captured[0]["subject"] or "")
    assert "â€”" not in (captured[0]["subject"] or "")
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in (
        captured[0]["html_body"] or ""
    )
    assert "tok%2Bwith%2Fchars%3D" in (captured[0]["html_body"] or "")
    assert "&lt;b&gt;Two Sum&lt;/b&gt;" in (captured[1]["html_body"] or "")
