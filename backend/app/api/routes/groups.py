import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.group import Group
from app.models.user import User, UserRole
from app.schemas.group import (
    GroupCreateRequest,
    GroupJoinRequest,
    GroupWithMembersResponse,
    StudentGroupInfoResponse,
    TeacherGroupResponse,
)

router = APIRouter(prefix="/groups", tags=["groups"])


def generate_join_code(db: Session, length: int = 8) -> str:
    alphabet = string.ascii_uppercase + string.digits

    for _ in range(20):
        code = "".join(secrets.choice(alphabet) for _ in range(length))
        exists = db.scalar(select(Group).where(Group.join_code == code))
        if not exists:
            return code

    raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to generate join code")


@router.post("/teacher", response_model=TeacherGroupResponse, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: GroupCreateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> TeacherGroupResponse:
    group = Group(
        name=payload.name.strip(),
        teacher_id=teacher.id,
        join_code=generate_join_code(db),
    )
    db.add(group)
    db.commit()
    db.refresh(group)

    return TeacherGroupResponse.model_validate(group)


@router.get("/teacher", response_model=list[TeacherGroupResponse])
def get_teacher_groups(
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> list[TeacherGroupResponse]:
    groups = db.scalars(select(Group).where(Group.teacher_id == teacher.id).order_by(Group.id.desc())).all()
    return [TeacherGroupResponse.model_validate(group) for group in groups]


@router.get("/teacher/{group_id}/members", response_model=GroupWithMembersResponse)
def get_group_members(
    group_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> GroupWithMembersResponse:
    group = db.scalar(select(Group).where(Group.id == group_id, Group.teacher_id == teacher.id))
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")

    students = db.scalars(
        select(User).where(User.group_id == group.id, User.role == UserRole.STUDENT).order_by(User.id)
    ).all()

    return GroupWithMembersResponse(
        id=group.id,
        name=group.name,
        join_code=group.join_code,
        students=students,
    )


@router.post("/join", response_model=TeacherGroupResponse)
def join_group(
    payload: GroupJoinRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> TeacherGroupResponse:
    code = payload.join_code.strip().upper()

    group = db.scalar(select(Group).where(Group.join_code == code))
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid join code")

    if student.group_id is not None:
        if student.group_id == group.id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Student already joined this group")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Student already joined another group")

    student.group_id = group.id
    db.add(student)
    db.commit()

    return TeacherGroupResponse.model_validate(group)


@router.get("/student", response_model=StudentGroupInfoResponse)
def get_student_group(
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentGroupInfoResponse:
    if student.group_id is None:
        return StudentGroupInfoResponse(group=None)

    group = db.get(Group, student.group_id)
    if group is None:
        return StudentGroupInfoResponse(group=None)

    return StudentGroupInfoResponse(group=TeacherGroupResponse.model_validate(group))
