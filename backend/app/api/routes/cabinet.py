from fastapi import APIRouter, Depends

from app.api.deps import require_roles
from app.models.user import User, UserRole

router = APIRouter(prefix="/cabinet", tags=["cabinet"])


@router.get("/student")
def student_cabinet(user: User = Depends(require_roles(UserRole.STUDENT))) -> dict[str, str]:
    return {"role": user.role.value, "message": "Student cabinet"}


@router.get("/teacher")
def teacher_cabinet(user: User = Depends(require_roles(UserRole.TEACHER))) -> dict[str, str]:
    return {"role": user.role.value, "message": "Teacher cabinet"}


@router.get("/admin")
def admin_cabinet(user: User = Depends(require_roles(UserRole.ADMIN))) -> dict[str, str]:
    return {"role": user.role.value, "message": "Admin cabinet"}
