import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

ALGORITHM = "HS256"
ACCESS_TOKEN_TYPE = "access"
password_hash = PasswordHash.recommended()
# Pre-computed dummy hash used to keep login verification timing consistent when a user is not found.
_DUMMY_PASSWORD_HASH = password_hash.hash("timing-normalization-placeholder-password")


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently for storage and lookup."""
    return email.strip().lower()


def hash_password(password: str) -> str:
    """Convert a plain password into a secure Argon2 hash."""
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """Verify a password against its stored hash."""
    return password_hash.verify(plain_password, hashed_password)


def verify_dummy_password(plain_password: str) -> None:
    """Run constant-time Argon2 verification when an account does not exist."""
    password_hash.verify(plain_password, _DUMMY_PASSWORD_HASH)


def create_access_token(subject: str, *, token_version: int = 1) -> str:
    expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": subject,
        "type": ACCESS_TOKEN_TYPE,
        "tv": token_version,
        "exp": expires_at,
    }

    return jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[ALGORITHM],
    )
    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def generate_secure_token() -> str:
    """Generate a cryptographically random URL-safe token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest for storing verification/reset tokens safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

