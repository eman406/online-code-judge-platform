
from fastapi import FastAPI, Depends

from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.deps import require_roles
from app.models import User, UserRole

app = FastAPI(
    title="Online Code Judge Platform",
    description="AI-powered online coding assessment platform",
    version="1.0.0",
)

app.include_router(auth_router)
app.include_router(users_router)


@app.get("/")
def root():
    return {
        "message": "Online Code Judge Platform Backend is running!",
        "status": "success",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "backend",
    }


@app.get("/admin/test")
def admin_test(
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    return {
        "message": "Admin access granted!",
        "user": current_user.full_name,
        "role": current_user.role.value,
    }
