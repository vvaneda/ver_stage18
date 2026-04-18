import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.course import ContentStatus, Course
from app.models.group import Group
from app.models.user import User, UserRole
from app.schemas.group import (
    GroupProgressSummaryResponse,
    GroupAssignCourseRequest,
    GroupCreateRequest,
    GroupStudentCourseProgressResponse,
    GroupStudentProgressResponse,
    GroupJoinRequest,
    GroupWithMembersResponse,
    StudentGroupInfoResponse,
    TeacherGroupResponse,
)
from app.services.gamification import calculate_course_unit_progress
from app.services.group_cleanup import clear_student_group_bound_data
from app.services.leaderboard import recalculate_group_leaderboard

router = APIRouter(prefix="/groups", tags=["groups"])


def _serialize_teacher_group(group: Group, db: Session) -> TeacherGroupResponse:
    assigned_course = db.get(Course, group.assigned_course_id) if group.assigned_course_id else None
    return TeacherGroupResponse(
        id=group.id,
        name=group.name,
        join_code=group.join_code,
        assigned_course_id=group.assigned_course_id,
        assigned_course_title=assigned_course.title if assigned_course else None,
        assigned_course_banner_url=assigned_course.banner_url if assigned_course else None,
    )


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

    return _serialize_teacher_group(group, db)


@router.get("/teacher", response_model=list[TeacherGroupResponse])
def get_teacher_groups(
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> list[TeacherGroupResponse]:
    groups = db.scalars(select(Group).where(Group.teacher_id == teacher.id).order_by(Group.id.desc())).all()
    return [_serialize_teacher_group(group, db) for group in groups]


@router.delete("/teacher/{group_id}")
def delete_teacher_group(
    group_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    group = db.scalar(select(Group).where(Group.id == group_id, Group.teacher_id == teacher.id))
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")

    students = db.scalars(
        select(User).where(User.group_id == group.id, User.role == UserRole.STUDENT).order_by(User.id.asc())
    ).all()
    for student in students:
        clear_student_group_bound_data(db, student)

    db.delete(group)
    db.commit()
    return {"detail": "Group deleted"}


@router.delete("/teacher/{group_id}/students/{student_id}")
def remove_student_from_group(
    group_id: int,
    student_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    group = db.scalar(select(Group).where(Group.id == group_id, Group.teacher_id == teacher.id))
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")

    student = db.scalar(
        select(User).where(
            User.id == student_id,
            User.role == UserRole.STUDENT,
            User.group_id == group.id,
        )
    )
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found in group")

    clear_student_group_bound_data(db, student)
    db.flush()
    recalculate_group_leaderboard(db, group.id)
    db.commit()
    return {"detail": "Student removed from group"}


@router.patch("/teacher/{group_id}/assign-course", response_model=TeacherGroupResponse)
def assign_course_to_group(
    group_id: int,
    payload: GroupAssignCourseRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> TeacherGroupResponse:
    group = db.scalar(select(Group).where(Group.id == group_id, Group.teacher_id == teacher.id))
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")

    if payload.course_id is None:
        group.assigned_course_id = None
    else:
        course = db.scalar(select(Course).where(Course.id == payload.course_id, Course.author_id == teacher.id))
        if course is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
        group.assigned_course_id = course.id

    db.add(group)
    db.commit()
    db.refresh(group)
    return _serialize_teacher_group(group, db)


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

    return _serialize_teacher_group(group, db)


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

    return StudentGroupInfoResponse(group=_serialize_teacher_group(group, db))


@router.get("/teacher/{group_id}/progress", response_model=GroupProgressSummaryResponse)
def get_group_progress(
    group_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> GroupProgressSummaryResponse:
    group = db.scalar(select(Group).where(Group.id == group_id, Group.teacher_id == teacher.id))
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")

    students = list(
        db.scalars(
            select(User).where(User.group_id == group.id, User.role == UserRole.STUDENT).order_by(User.id.asc())
        ).all()
    )

    published_courses: list[Course] = []
    if group.assigned_course_id is not None:
        assigned = db.scalar(
            select(Course).where(
                Course.id == group.assigned_course_id,
                Course.author_id == teacher.id,
                Course.status == ContentStatus.PUBLISHED,
            )
        )
        if assigned is not None:
            published_courses = [assigned]

    student_rows: list[GroupStudentProgressResponse] = []
    total_avg = 0
    for student in students:
        course_rows: list[GroupStudentCourseProgressResponse] = []
        student_sum = 0

        for course in published_courses:
            completed_units_count, total_units_count, progress_percent = calculate_course_unit_progress(
                db=db,
                user_id=student.id,
                course_id=course.id,
            )

            course_rows.append(
                GroupStudentCourseProgressResponse(
                    course_id=course.id,
                    course_title=course.title,
                    progress_percent=progress_percent,
                    completed_lessons_count=completed_units_count,
                    total_lessons_count=total_units_count,
                )
            )
            student_sum += progress_percent

        average = int(student_sum / len(course_rows)) if course_rows else 0
        total_avg += average
        student_rows.append(
            GroupStudentProgressResponse(
                student_id=student.id,
                student_email=student.email,
                student_name=student.full_name,
                average_progress_percent=average,
                courses=course_rows,
            )
        )

    group_avg = int(total_avg / len(student_rows)) if student_rows else 0
    return GroupProgressSummaryResponse(
        group_id=group.id,
        group_name=group.name,
        students_count=len(student_rows),
        group_average_progress_percent=group_avg,
        students=student_rows,
    )
