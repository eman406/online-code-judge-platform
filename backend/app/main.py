from typing import Annotated

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.deps import require_roles
from app.api.problems import router as problems_router
from app.api.submissions import router as submissions_router
from app.api.test_cases import router as test_cases_router
from app.api.users import router as users_router
from app.core.config import settings
from app.db.session import get_db
from app.models import User, UserRole

app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered online coding assessment platform",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(problems_router)
app.include_router(test_cases_router)
app.include_router(submissions_router)
app.include_router(dashboard_router)


@app.get("/")
def root():
    return {
        "message": "Online Code Judge Platform Backend is running!",
        "status": "success",
    }


@app.get("/health")
def health_check(db: Annotated[Session, Depends(get_db)]):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "unhealthy",
                "service": "backend",
                "database": "disconnected",
            },
        )

    return {
        "status": "healthy",
        "service": "backend",
        "database": "connected",
    }


@app.get("/admin/test")
def admin_test(
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
):
    return {
        "message": "Admin access granted!",
        "user": current_user.full_name,
        "role": current_user.role.value,
    }
