from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_secure_token,
    hash_password,
    hash_token,
    normalize_email,
    verify_dummy_password,
    verify_password,
)
from app.db.session import get_db
from app.models import AuthToken, AuthTokenType, User, UserRole
from app.schemas.auth import (
    EmailRequest,
    MessageResponse,
    ResetPasswordRequest,
    Token,
    UserLogin,
    UserRegister,
    UserResponse,
    VerifyEmailRequest,
)
from app.services.email_service import (
    send_password_reset_email,
    send_verification_email,
)
from app.services.queue_service import queue_client

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _issue_auth_token(
    db: Session,
    *,
    user_id: int,
    token_type: AuthTokenType,
    expires_delta: timedelta,
) -> str:
    now = datetime.now(UTC)
    db.query(AuthToken).filter(
        AuthToken.user_id == user_id,
        AuthToken.token_type == token_type,
        AuthToken.used_at.is_(None),
    ).update({"used_at": now}, synchronize_session=False)

    raw_token = generate_secure_token()
    token_record = AuthToken(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        token_type=token_type,
        expires_at=now + expires_delta,
    )
    db.add(token_record)
    db.commit()
    return raw_token


def _consume_valid_token(
    db: Session,
    *,
    raw_token: str,
    token_type: AuthTokenType,
) -> AuthToken:
    now = datetime.now(UTC)
    token_digest = hash_token(raw_token)
    claimed = (
        db.query(AuthToken)
        .filter(
            AuthToken.token_hash == token_digest,
            AuthToken.token_type == token_type,
            AuthToken.used_at.is_(None),
            AuthToken.expires_at > now,
        )
        .update({"used_at": now}, synchronize_session=False)
    )
    if claimed == 1:
        token_record = (
            db.query(AuthToken)
            .filter(
                AuthToken.token_hash == token_digest,
                AuthToken.token_type == token_type,
            )
            .first()
        )
        if token_record:
            return token_record

    token_record = (
        db.query(AuthToken)
        .filter(
            AuthToken.token_hash == token_digest,
            AuthToken.token_type == token_type,
        )
        .first()
    )
    if not token_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification or reset token",
        )
    if token_record.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token has already been used",
        )
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Token has expired",
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    user_data: UserRegister,
    db: Annotated[Session, Depends(get_db)],
):
    normalized_email = normalize_email(user_data.email)

    existing_user = (
        db.query(User).filter(func.lower(User.email) == normalized_email).first()
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    new_user = User(
        full_name=user_data.full_name.strip(),
        email=normalized_email,
        hashed_password=hash_password(user_data.password),
        role=UserRole.STUDENT,
        is_active=True,
        is_verified=False,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    raw_token = _issue_auth_token(
        db,
        user_id=new_user.id,
        token_type=AuthTokenType.EMAIL_VERIFICATION,
        expires_delta=timedelta(hours=settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
    )
    send_verification_email(
        to_email=new_user.email,
        full_name=new_user.full_name,
        raw_token=raw_token,
    )

    return new_user


@router.post("/login", response_model=Token)
def login_user(
    user_data: UserLogin,
    db: Annotated[Session, Depends(get_db)],
):
    normalized_email = normalize_email(user_data.email)
    if not queue_client.check_rate_limit(
        f"codejudge:rl:login:{normalized_email}", limit=15, window_seconds=60
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait a minute and try again.",
        )

    user = db.query(User).filter(func.lower(User.email) == normalized_email).first()

    if not user:
        verify_dummy_password(user_data.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    if not verify_password(user_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    if settings.REQUIRE_VERIFIED_EMAIL_ON_LOGIN and not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email address is not verified",
        )

    access_token = create_access_token(str(user.id), token_version=user.token_version)

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: Annotated[User, Depends(get_current_user)],
):
    return current_user


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(
    payload: VerifyEmailRequest,
    db: Annotated[Session, Depends(get_db)],
):
    token_record = _consume_valid_token(
        db,
        raw_token=payload.token,
        token_type=AuthTokenType.EMAIL_VERIFICATION,
    )
    user = db.query(User).filter(User.id == token_record.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    now = datetime.now(UTC)
    user.is_verified = True
    token_record.used_at = now
    db.commit()

    return MessageResponse(message="Email verified successfully")


@router.post("/resend-verification", response_model=MessageResponse)
def resend_verification(
    payload: EmailRequest,
    db: Annotated[Session, Depends(get_db)],
):
    normalized_email = normalize_email(payload.email)
    if not queue_client.check_rate_limit(
        f"codejudge:rl:resend:{normalized_email}", limit=10, window_seconds=60
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verification requests. Please wait a minute and try again.",
        )
    user = db.query(User).filter(func.lower(User.email) == normalized_email).first()

    if user and user.is_active and not user.is_verified:
        raw_token = _issue_auth_token(
            db,
            user_id=user.id,
            token_type=AuthTokenType.EMAIL_VERIFICATION,
            expires_delta=timedelta(hours=settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
        )
        send_verification_email(
            to_email=user.email,
            full_name=user.full_name,
            raw_token=raw_token,
        )

    return MessageResponse(
        message="If an unverified account exists for that email, a verification link has been sent."
    )


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(
    payload: EmailRequest,
    db: Annotated[Session, Depends(get_db)],
):
    normalized_email = normalize_email(payload.email)
    if not queue_client.check_rate_limit(
        f"codejudge:rl:reset:{normalized_email}", limit=10, window_seconds=60
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many password reset requests. Please wait a minute and try again.",
        )
    user = db.query(User).filter(func.lower(User.email) == normalized_email).first()

    if user and user.is_active:
        raw_token = _issue_auth_token(
            db,
            user_id=user.id,
            token_type=AuthTokenType.PASSWORD_RESET,
            expires_delta=timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
        )
        send_password_reset_email(
            to_email=user.email,
            full_name=user.full_name,
            raw_token=raw_token,
        )

    return MessageResponse(
        message="If an active account exists for that email, a password reset link has been sent."
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    db: Annotated[Session, Depends(get_db)],
):
    token_record = _consume_valid_token(
        db,
        raw_token=payload.token,
        token_type=AuthTokenType.PASSWORD_RESET,
    )
    user = db.query(User).filter(User.id == token_record.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is unavailable for password reset",
        )

    user.hashed_password = hash_password(payload.new_password)
    user.token_version += 1
    db.commit()

    return MessageResponse(message="Password reset successfully")

    