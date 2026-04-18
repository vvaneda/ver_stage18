from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.engagement import (
    EngagementComponentsResponse,
    EngagementTrendPointResponse,
    GroupEngagementDashboardResponse,
    GroupStudentEngagementResponse,
    StudentEngagementCardResponse,
    StudentRecentQuizAttemptResponse,
    StudentRecentSubmissionResponse,
)
from app.services.engagement_metrics import (
    DEFAULT_WINDOW_DAYS,
    build_interpretation_lines,
    calculate_student_engagement,
    ensure_teacher_group_or_404,
    get_previous_snapshot_mf,
    list_student_snapshots,
    student_progress_percent,
    student_recent_quiz_attempts,
    student_recent_submissions,
    teacher_group_students,
    upsert_engagement_snapshot,
)

router = APIRouter(prefix="/teacher-analytics", tags=["teacher-analytics"])


@router.get("/groups/{group_id}/engagement", response_model=GroupEngagementDashboardResponse)
def get_group_engagement_dashboard(
    group_id: int,
    window_days: int = Query(default=DEFAULT_WINDOW_DAYS, ge=1, le=90),
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> GroupEngagementDashboardResponse:
    group = ensure_teacher_group_or_404(db, teacher.id, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")

    students = teacher_group_students(db, group.id)
    rows: list[GroupStudentEngagementResponse] = []
    mf_total = 0.0
    high_risk = 0

    for student in students:
        previous_mf = get_previous_snapshot_mf(db, student.id, window_days=window_days)
        result = calculate_student_engagement(
            db,
            student,
            window_days=window_days,
            previous_m_f=previous_mf,
        )
        upsert_engagement_snapshot(db, student, result, window_days=window_days)

        progress = student_progress_percent(db, student)
        rows.append(
            GroupStudentEngagementResponse(
                student_id=student.id,
                student_name=student.full_name,
                student_email=student.email,
                progress_percent=progress,
                m_f=round(result.m_f, 2),
                m_lin=round(result.m_lin, 4),
                category=result.category,
                risk_level=result.risk_level,
                risk_flags=result.risk_flags,
            )
        )
        mf_total += result.m_f
        if result.risk_level == "high":
            high_risk += 1

    db.commit()

    avg_mf = (mf_total / len(rows)) if rows else 0.0
    return GroupEngagementDashboardResponse(
        group_id=group.id,
        group_name=group.name,
        window_days=window_days,
        students_count=len(rows),
        average_m_f=round(avg_mf, 2),
        high_risk_students=high_risk,
        students=rows,
    )


@router.get("/groups/{group_id}/students/{student_id}", response_model=StudentEngagementCardResponse)
def get_student_engagement_card(
    group_id: int,
    student_id: int,
    window_days: int = Query(default=DEFAULT_WINDOW_DAYS, ge=1, le=90),
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> StudentEngagementCardResponse:
    group = ensure_teacher_group_or_404(db, teacher.id, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")

    student = next((item for item in teacher_group_students(db, group.id) if item.id == student_id), None)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found in group")

    previous_mf = get_previous_snapshot_mf(db, student.id, window_days=window_days)
    result = calculate_student_engagement(
        db,
        student,
        window_days=window_days,
        previous_m_f=previous_mf,
    )
    upsert_engagement_snapshot(db, student, result, window_days=window_days)

    trend = list_student_snapshots(db, student.id, limit=12)
    recent_submissions = student_recent_submissions(db, student.id, limit=5)
    recent_quiz_attempts = student_recent_quiz_attempts(db, student.id, limit=5)
    progress = student_progress_percent(db, student)

    db.commit()

    return StudentEngagementCardResponse(
        student_id=student.id,
        student_name=student.full_name,
        student_email=student.email,
        group_id=group.id,
        group_name=group.name,
        progress_percent=progress,
        m_f=round(result.m_f, 2),
        m_lin=round(result.m_lin, 4),
        category=result.category,
        category_label=result.category_label,
        components=EngagementComponentsResponse(
            b=round(result.components.b, 4),
            c=round(result.components.c, 4),
            e=round(result.components.e, 4),
            b1=round(result.components.b1, 4),
            b2=round(result.components.b2, 4),
            b3=round(result.components.b3, 4),
            c1=round(result.components.c1, 4),
            c2=round(result.components.c2, 4),
            c3=round(result.components.c3, 4),
            e1=round(result.components.e1, 4),
            e2=round(result.components.e2, 4),
            e3=round(result.components.e3, 4),
        ),
        risk_level=result.risk_level,
        risk_flags=result.risk_flags,
        interpretation=build_interpretation_lines(result),
        trend=[
            EngagementTrendPointResponse(
                window_start=item.window_start,
                window_end=item.window_end,
                computed_at=item.computed_at,
                m_f=round(float(item.m_f), 2),
                category=item.engagement_category,
            )
            for item in trend
        ],
        recent_submissions=[
            StudentRecentSubmissionResponse(
                submission_id=submission.id,
                task_id=submission.task_id,
                lesson_id=lesson_id,
                status=submission.status.value,
                result=submission.result.value if submission.result else None,
                score=submission.score,
                created_at=submission.created_at,
            )
            for submission, lesson_id in recent_submissions
        ],
        recent_quiz_attempts=[
            StudentRecentQuizAttemptResponse(
                attempt_id=item.id,
                lesson_id=item.lesson_id,
                quiz_id=item.quiz_id,
                is_correct=item.is_correct,
                attempt_number=item.attempt_number,
                created_at=item.created_at,
            )
            for item in recent_quiz_attempts
        ],
    )
