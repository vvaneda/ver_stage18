from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.profile import ProfileResponse, ProfileUpdateRequest

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("/me", response_model=ProfileResponse)
def get_my_profile(current_user: User = Depends(get_current_user)) -> ProfileResponse:
    return ProfileResponse.model_validate(current_user)


@router.patch("/me", response_model=ProfileResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    if current_user.role == UserRole.STUDENT:
        if payload.teacher_subject is not None or payload.admin_note is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Student can update only student profile fields",
            )
        current_user.full_name = payload.full_name
        current_user.student_grade = payload.student_grade

    elif current_user.role == UserRole.TEACHER:
        if payload.student_grade is not None or payload.admin_note is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Teacher can update only teacher profile fields",
            )
        current_user.full_name = payload.full_name
        current_user.teacher_subject = payload.teacher_subject

    else:
        if payload.student_grade is not None or payload.teacher_subject is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Admin can update only admin profile fields",
            )
        current_user.full_name = payload.full_name
        current_user.admin_note = payload.admin_note

    db.add(current_user)
    db.commit()
    db.refresh(current_user)

    return ProfileResponse.model_validate(current_user)
