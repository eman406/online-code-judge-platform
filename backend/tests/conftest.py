import uuid
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.session import engine, get_db
from app.main import app
from app.models import User, UserRole


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Run each test inside a rolled-back PostgreSQL transaction savepoint."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test session."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def make_unique_email(prefix: str = "user") -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@example.com"


@pytest.fixture()
def create_user(db_session: Session):
    """Factory fixture to create users with any role and state."""

    def _create_user(
        *,
        full_name: str = "Test User",
        email: str | None = None,
        password: str = "StrongPass123!",
        role: UserRole = UserRole.STUDENT,
        is_active: bool = True,
        is_verified: bool = True,
    ) -> User:
        user = User(
            full_name=full_name,
            email=email or make_unique_email(role.value),
            hashed_password=hash_password(password),
            role=role,
            is_active=is_active,
            is_verified=is_verified,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user

    return _create_user


@pytest.fixture()
def admin_user(create_user) -> User:
    return create_user(full_name="Admin User", role=UserRole.ADMIN)


@pytest.fixture()
def teacher_user(create_user) -> User:
    return create_user(full_name="Teacher User", role=UserRole.TEACHER)


@pytest.fixture()
def student_user(create_user) -> User:
    return create_user(full_name="Student User", role=UserRole.STUDENT)


def auth_headers_for(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}
