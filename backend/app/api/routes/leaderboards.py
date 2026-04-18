from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.group import Group
from app.models.user import User, UserRole
from app.schemas.leaderboard import (
    LeaderboardTopResponse,
    StudentLeaderboardResponse,
    StudentPositionResponse,
    TeacherLeaderboardResponse,
)
from app.services.leaderboard import (
    TOP_LIMIT_DEFAULT,
    TOP_LIMIT_MAX,
    entry_to_public_payload,
    ensure_group_for_admin,
    ensure_group_for_teacher,
    leaderboard_entries,
    recalculate_group_leaderboard,
    student_encouragement,
    top_entries,
)

router = APIRouter(prefix="/leaderboards", tags=["leaderboards"])


def _resolve_teacher_or_admin_group(db: Session, user: User, group_id: int) -> Group:
    if user.role == UserRole.ADMIN:
        group = ensure_group_for_admin(db, group_id)
    else:
        group = ensure_group_for_teacher(db, user.id, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    return group


@router.get("/student/me", response_model=StudentLeaderboardResponse)
def get_student_leaderboard(
    top: int = Query(default=TOP_LIMIT_DEFAULT, ge=1, le=TOP_LIMIT_MAX),
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentLeaderboardResponse:
    if student.group_id is None:
        return StudentLeaderboardResponse(
            group_id=None,
            group_name=None,
            participants_count=0,
            top_limit=top,
            top=[],
            my_position=None,
            encouragement="Вступите в группу, чтобы видеть мягкий рейтинг прогресса.",
            last_calculated_at=None,
        )

    group = db.get(Group, student.group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")

    leaderboard = recalculate_group_leaderboard(db, group.id)
    if leaderboard is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leaderboard is unavailable")

    entries = leaderboard_entries(db, leaderboard.id)
    top_items = top_entries(db, leaderboard.id, limit=top)
    my_entry = next((entry for entry in entries if entry.user_id == student.id), None)
    db.commit()

    my_rank = int(my_entry.rank) if my_entry is not None else None
    return StudentLeaderboardResponse(
        group_id=group.id,
        group_name=group.name,
        participants_count=len(entries),
        top_limit=top,
        top=[entry_to_public_payload(entry) for entry in top_items],
        my_position=entry_to_public_payload(my_entry) if my_entry is not None else None,
        encouragement=student_encouragement(my_rank),
        last_calculated_at=leaderboard.last_calculated_at,
    )


@router.get("/groups/{group_id}", response_model=TeacherLeaderboardResponse)
def get_group_leaderboard(
    group_id: int,
    user: User = Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> TeacherLeaderboardResponse:
    group = _resolve_teacher_or_admin_group(db, user, group_id)
    leaderboard = recalculate_group_leaderboard(db, group.id)
    if leaderboard is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leaderboard is unavailable")
    entries = leaderboard_entries(db, leaderboard.id)
    db.commit()
    return TeacherLeaderboardResponse(
        group_id=group.id,
        group_name=group.name,
        participants_count=len(entries),
        entries=[entry_to_public_payload(entry) for entry in entries],
        last_calculated_at=leaderboard.last_calculated_at,
    )


@router.get("/groups/{group_id}/top", response_model=LeaderboardTopResponse)
def get_group_leaderboard_top(
    group_id: int,
    limit: int = Query(default=TOP_LIMIT_DEFAULT, ge=1, le=TOP_LIMIT_MAX),
    user: User = Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> LeaderboardTopResponse:
    group = _resolve_teacher_or_admin_group(db, user, group_id)
    leaderboard = recalculate_group_leaderboard(db, group.id)
    if leaderboard is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leaderboard is unavailable")
    entries = leaderboard_entries(db, leaderboard.id)
    top_items = top_entries(db, leaderboard.id, limit=limit)
    db.commit()
    return LeaderboardTopResponse(
        group_id=group.id,
        group_name=group.name,
        limit=limit,
        participants_count=len(entries),
        top=[entry_to_public_payload(entry) for entry in top_items],
        last_calculated_at=leaderboard.last_calculated_at,
    )


@router.get("/groups/{group_id}/students/{student_id}/position", response_model=StudentPositionResponse)
def get_group_student_position(
    group_id: int,
    student_id: int,
    user: User = Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> StudentPositionResponse:
    group = _resolve_teacher_or_admin_group(db, user, group_id)
    leaderboard = recalculate_group_leaderboard(db, group.id)
    if leaderboard is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leaderboard is unavailable")
    entries = leaderboard_entries(db, leaderboard.id)
    entry = next((item for item in entries if item.user_id == student_id), None)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found in group leaderboard")
    db.commit()
    return StudentPositionResponse(
        group_id=group.id,
        group_name=group.name,
        participant_count=len(entries),
        student_position=entry_to_public_payload(entry),
        last_calculated_at=leaderboard.last_calculated_at,
    )
