from pydantic import BaseModel

from app.models import UserRole
from app.schemas.auth import UserResponse


class UserRoleUpdate(BaseModel):
    role: UserRole


class UserStatusUpdate(BaseModel):
    is_active: bool


class PaginatedUsersResponse(BaseModel):
    items: list[UserResponse]
    total: int
    skip: int
    limit: int