from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.badge import UserBadge
from app.models.user import User, UserRole
from app.schemas.achievements import (
    StudentAchievementsResponse,
    StudentBadgeItem,
    StudentBadgePopupResponse,
    StudentStreakResponse,
)
from app.services.achievements import list_user_badges, pop_new_user_badges

router = APIRouter(prefix="/achievements", tags=["achievements"])


def _to_badge_item(item: UserBadge) -> StudentBadgeItem:
    return StudentBadgeItem(
        code=item.badge.code,
        title=item.badge.title,
        description=item.badge.description,
        icon=item.badge.icon,
        awarded_at=item.awarded_at,
    )


@router.get("/student", response_model=StudentAchievementsResponse)
def get_student_achievements(
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentAchievementsResponse:
    items = list_user_badges(db, student.id)

    return StudentAchievementsResponse(badges=[_to_badge_item(item) for item in items])


@router.get("/student/streak", response_model=StudentStreakResponse)
def get_student_streak(
    student: User = Depends(require_roles(UserRole.STUDENT)),
) -> StudentStreakResponse:
    return StudentStreakResponse(
        current_streak=int(student.current_streak or 0),
        longest_streak=int(student.longest_streak or 0),
        last_activity_date=student.last_activity_date,
    )


@router.get("/student/new", response_model=StudentBadgePopupResponse)
def get_new_student_achievements(
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentBadgePopupResponse:
    items = pop_new_user_badges(db, student.id)

    db.commit()
    return StudentBadgePopupResponse(items=[_to_badge_item(item) for item in items])
