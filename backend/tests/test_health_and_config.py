import pytest
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.db.session import get_db
from app.main import app


def test_root_and_health_connected(client):
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["status"] == "success"

    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json() == {
        "status": "healthy",
        "service": "backend",
        "database": "connected",
    }


def test_health_returns_503_when_database_unavailable(client):
    class BrokenDB:
        def execute(self, *_args, **_kwargs):
            raise SQLAlchemyError("connection refused")

    def override_broken_db():
        yield BrokenDB()

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_broken_db
    try:
        res = client.get("/health")
    finally:
        if previous is not None:
            app.dependency_overrides[get_db] = previous
        else:
            app.dependency_overrides.pop(get_db, None)

    assert res.status_code == 503
    assert res.json() == {
        "status": "unhealthy",
        "service": "backend",
        "database": "disconnected",
    }


def test_cors_headers_allow_configured_frontend_origin(client):
    res = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert res.headers.get("access-control-allow-credentials") == "true"


def test_settings_rejects_weak_or_missing_secret_in_production():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+psycopg://user:pass@localhost:5432/db",
            SECRET_KEY="",
        )

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+psycopg://user:pass@localhost:5432/db",
            SECRET_KEY="development-only-change-this-secret",
        )

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            ENVIRONMENT="development",
            DATABASE_URL="postgresql+psycopg://user:pass@localhost:5432/db",
            SECRET_KEY="a-very-long-random-development-secret-key-123456",
            CORS_ORIGINS="*",
        )
