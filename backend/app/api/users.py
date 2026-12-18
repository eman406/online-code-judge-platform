from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import Problem, Submission, TestCase, User, UserRole
from app.schemas.auth import UserResponse
from app.schemas.user import PaginatedUsersResponse, UserRoleUpdate, UserStatusUpdate

router = APIRouter(
    prefix="/users",
    tags=["User Management"],
)

AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
DbSession = Annotated[Session, Depends(get_db)]


def _active_admin_count(db: Session) -> int:
    return (
        db.query(User)
        .filter(User.role == UserRole.ADMIN, User.is_active.is_(True))
        .count()
    )


@router.get("/", response_model=PaginatedUsersResponse)
def get_all_users(
    db: DbSession,
    current_admin: AdminUser,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    role: Annotated[UserRole | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
):
    query = db.query(User)
    if role is not None:
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)

    total = query.count()
    items = query.order_by(User.id).offset(skip).limit(limit).all()

    return PaginatedUsersResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{user_id}", response_model=UserResponse)
def get_user_by_id(
    user_id: int,
    db: DbSession,
    current_admin: AdminUser,
):
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return user


@router.put("/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: int,
    role_data: UserRoleUpdate,
    db: DbSession,
    current_admin: AdminUser,
):
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.id == current_admin.id and role_data.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot demote your own admin account",
        )

    if (
        user.role == UserRole.ADMIN
        and user.is_active
        and role_data.role != UserRole.ADMIN
        and _active_admin_count(db) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot demote the last active administrator",
        )

    user.role = role_data.role

    db.commit()
    db.refresh(user)

    return user


@router.put("/{user_id}/status", response_model=UserResponse)
def update_user_status(
    user_id: int,
    status_data: UserStatusUpdate,
    db: DbSession,
    current_admin: AdminUser,
):
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.id == current_admin.id and not status_data.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account",
        )

    if (
        user.role == UserRole.ADMIN
        and user.is_active
        and not status_data.is_active
        and _active_admin_count(db) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate the last active administrator",
        )

    user.is_active = status_data.is_active

    db.commit()
    db.refresh(user)

    return user


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    db: DbSession,
    current_admin: AdminUser,
):
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account",
        )

    if user.role == UserRole.ADMIN and user.is_active and _active_admin_count(db) <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete the last active administrator",
        )

    has_records = (
        db.query(Submission.id).filter(Submission.user_id == user.id).first()
        is not None
        or db.query(Problem.id).filter(Problem.created_by == user.id).first()
        is not None
        or db.query(TestCase.id).filter(TestCase.reviewed_by == user.id).first()
        is not None
    )
    if has_records:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User has historical academic records and cannot be deleted; deactivate the account instead.",
        )

    db.delete(user)
    db.commit()

    return {
        "message": "User deleted successfully",
        "user_id": user_id,
    }