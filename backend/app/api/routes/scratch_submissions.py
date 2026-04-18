from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session, aliased

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.course import Course, CourseModule, Lesson, LessonStep
from app.models.group import Group
from app.models.scratch_submission import ScratchSubmission, ScratchSubmissionResult, ScratchSubmissionStatus
from app.models.user import User, UserRole
from app.schemas.scratch import (
    ScratchSubmissionHistoryResponse,
    ScratchSubmissionResponse,
    ScratchSubmissionReviewRequest,
    ScratchSubmissionTeacherDetailResponse,
    ScratchSubmissionTeacherListItem,
)
from app.services.gamification import apply_submission_xp
from app.services.achievements import AchievementEvent, process_user_achievement_event
from app.services.engagement_events import EngagementEventType, track_engagement_event

router = APIRouter(prefix="/scratch-submissions", tags=["scratch-submissions"])


def _attempt_map_for_pairs(db: Session, pairs: set[tuple[int, int]]) -> dict[int, int]:
    attempt_map: dict[int, int] = {}
    for user_id, task_id in pairs:
        attempts = list(
            db.scalars(
                select(ScratchSubmission)
                .where(
                    ScratchSubmission.user_id == user_id,
                    ScratchSubmission.task_id == task_id,
                )
                .order_by(ScratchSubmission.created_at.asc(), ScratchSubmission.id.asc())
            ).all()
        )
        for index, item in enumerate(attempts, start=1):
            attempt_map[item.id] = index
    return attempt_map


def _teacher_submission_rows(
    db: Session,
    teacher_id: int,
    group_id: int | None = None,
    task_id: int | None = None,
    status_filter: str | None = None,
) -> list[tuple[ScratchSubmission, User, Group | None, LessonStep, Lesson]]:
    Reviewer = aliased(User)
    query = (
        select(ScratchSubmission, User, Group, LessonStep, Lesson, Reviewer)
        .join(User, User.id == ScratchSubmission.user_id)
        .outerjoin(Group, Group.id == User.group_id)
        .join(LessonStep, LessonStep.id == ScratchSubmission.task_id)
        .join(Lesson, Lesson.id == LessonStep.lesson_id)
        .join(CourseModule, CourseModule.id == Lesson.module_id)
        .join(Course, Course.id == CourseModule.course_id)
        .outerjoin(Reviewer, Reviewer.id == ScratchSubmission.reviewed_by_id)
        .where(Course.author_id == teacher_id)
        .order_by(desc(ScratchSubmission.created_at), desc(ScratchSubmission.id))
    )

    if group_id is not None:
        query = query.where(User.group_id == group_id)
    if task_id is not None:
        query = query.where(ScratchSubmission.task_id == task_id)
    if status_filter:
        normalized = status_filter.strip().lower()
        status_values = {item.value for item in ScratchSubmissionStatus}
        result_values = {item.value for item in ScratchSubmissionResult}
        if normalized in status_values and normalized in result_values:
            query = query.where(
                or_(
                    ScratchSubmission.status == ScratchSubmissionStatus(normalized),
                    ScratchSubmission.result == ScratchSubmissionResult(normalized),
                )
            )
        elif normalized in status_values:
            query = query.where(ScratchSubmission.status == ScratchSubmissionStatus(normalized))
        elif normalized in result_values:
            query = query.where(ScratchSubmission.result == ScratchSubmissionResult(normalized))

    rows = db.execute(query).all()
    return [(submission, student, group, step, lesson) for submission, student, group, step, lesson, _ in rows]


def _get_submission_for_teacher_or_404(
    db: Session,
    teacher_id: int,
    submission_id: int,
) -> tuple[ScratchSubmission, User, Group | None, LessonStep, Lesson, User | None]:
    Reviewer = aliased(User)
    row = db.execute(
        select(ScratchSubmission, User, Group, LessonStep, Lesson, Reviewer)
        .join(User, User.id == ScratchSubmission.user_id)
        .outerjoin(Group, Group.id == User.group_id)
        .join(LessonStep, LessonStep.id == ScratchSubmission.task_id)
        .join(Lesson, Lesson.id == LessonStep.lesson_id)
        .join(CourseModule, CourseModule.id == Lesson.module_id)
        .join(Course, Course.id == CourseModule.course_id)
        .outerjoin(Reviewer, Reviewer.id == ScratchSubmission.reviewed_by_id)
        .where(
            ScratchSubmission.id == submission_id,
            Course.author_id == teacher_id,
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
    return row


@router.get("", response_model=list[ScratchSubmissionTeacherListItem])
def list_teacher_submissions(
    group_id: int | None = Query(default=None),
    task_id: int | None = Query(default=None),
    status_value: str | None = Query(default=None, alias="status"),
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> list[ScratchSubmissionTeacherListItem]:
    rows = _teacher_submission_rows(
        db=db,
        teacher_id=teacher.id,
        group_id=group_id,
        task_id=task_id,
        status_filter=status_value,
    )
    pairs = {(submission.user_id, submission.task_id) for submission, _, _, _, _ in rows}
    attempt_map = _attempt_map_for_pairs(db, pairs)

    items: list[ScratchSubmissionTeacherListItem] = []
    for submission, student, group, step, lesson in rows:
        items.append(
            ScratchSubmissionTeacherListItem(
                id=submission.id,
                attempt_number=attempt_map.get(submission.id, 1),
                user_id=student.id,
                student_name=student.full_name or student.email,
                group_id=group.id if group else None,
                group_name=group.name if group else None,
                lesson_id=lesson.id,
                lesson_title=lesson.title,
                task_id=step.id,
                task_title=step.title or f"Scratch step #{step.id}",
                status=submission.status,
                result=submission.result,
                score=submission.score,
                created_at=submission.created_at,
                reviewed_at=submission.reviewed_at,
            )
        )
    return items


@router.get("/{submission_id}", response_model=ScratchSubmissionTeacherDetailResponse)
def get_teacher_submission_detail(
    submission_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> ScratchSubmissionTeacherDetailResponse:
    submission, student, group, step, lesson, reviewer = _get_submission_for_teacher_or_404(db, teacher.id, submission_id)
    attempt_map = _attempt_map_for_pairs(db, {(submission.user_id, submission.task_id)})

    return ScratchSubmissionTeacherDetailResponse(
        id=submission.id,
        attempt_number=attempt_map.get(submission.id, 1),
        user_id=student.id,
        student_name=student.full_name or student.email,
        student_email=student.email,
        group_id=group.id if group else None,
        group_name=group.name if group else None,
        lesson_id=lesson.id,
        lesson_title=lesson.title,
        task_id=step.id,
        task_title=step.title or f"Scratch step #{step.id}",
        task_content=step.content,
        task_type=step.scratch_task_type.value if step.scratch_task_type else None,
        status=submission.status,
        result=submission.result,
        score=submission.score,
        feedback=submission.feedback,
        reviewed_by_id=submission.reviewed_by_id,
        reviewed_by_name=(reviewer.full_name or reviewer.email) if reviewer else None,
        project_data=submission.project_data,
        created_at=submission.created_at,
        reviewed_at=submission.reviewed_at,
    )


@router.get("/{submission_id}/history", response_model=ScratchSubmissionHistoryResponse)
def get_teacher_submission_history(
    submission_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> ScratchSubmissionHistoryResponse:
    submission, _, _, _, _, _ = _get_submission_for_teacher_or_404(db, teacher.id, submission_id)
    attempts = list(
        db.scalars(
            select(ScratchSubmission)
            .where(
                ScratchSubmission.user_id == submission.user_id,
                ScratchSubmission.task_id == submission.task_id,
            )
            .order_by(ScratchSubmission.created_at.desc(), ScratchSubmission.id.desc())
        ).all()
    )
    attempt_map = _attempt_map_for_pairs(db, {(submission.user_id, submission.task_id)})
    return ScratchSubmissionHistoryResponse(
        task_id=submission.task_id,
        user_id=submission.user_id,
        attempts=[
            ScratchSubmissionResponse(
                id=item.id,
                user_id=item.user_id,
                task_id=item.task_id,
                status=item.status,
                result=item.result,
                feedback=item.feedback,
                score=item.score,
                reviewed_by_id=item.reviewed_by_id,
                reviewed_at=item.reviewed_at,
                attempt_number=attempt_map.get(item.id, 1),
                created_at=item.created_at,
            )
            for item in attempts
        ],
    )


@router.post("/{submission_id}/review", response_model=ScratchSubmissionTeacherDetailResponse)
def review_submission(
    submission_id: int,
    payload: ScratchSubmissionReviewRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> ScratchSubmissionTeacherDetailResponse:
    submission, student, group, step, lesson, _ = _get_submission_for_teacher_or_404(db, teacher.id, submission_id)

    submission.status = ScratchSubmissionStatus.CHECKED
    submission.result = payload.result
    submission.score = payload.score
    submission.feedback = payload.feedback
    submission.reviewed_by_id = teacher.id
    submission.reviewed_at = datetime.now(UTC)
    db.add(submission)
    attempt_map = _attempt_map_for_pairs(db, {(submission.user_id, submission.task_id)})
    attempt_number = attempt_map.get(submission.id, 1)
    apply_submission_xp(
        db=db,
        submission=submission,
        task_type=step.scratch_task_type,
        attempt_number=attempt_number,
    )
    if payload.result == ScratchSubmissionResult.PASS:
        process_user_achievement_event(
            db=db,
            user=student,
            event=AchievementEvent.SCRATCH_SUCCESS,
        )
        track_engagement_event(
            db,
            user_id=student.id,
            event_type=EngagementEventType.SCRATCH_REVIEW_PASS,
            group_id=student.group_id,
            lesson_id=lesson.id,
            step_id=step.id,
            submission_id=submission.id,
            payload={"attempt_number": attempt_number, "score": payload.score},
        )
    else:
        track_engagement_event(
            db,
            user_id=student.id,
            event_type=EngagementEventType.SCRATCH_REVIEW_FAIL,
            group_id=student.group_id,
            lesson_id=lesson.id,
            step_id=step.id,
            submission_id=submission.id,
            payload={"attempt_number": attempt_number, "score": payload.score},
        )
    db.commit()
    db.refresh(submission)

    reviewer = db.get(User, teacher.id)
    return ScratchSubmissionTeacherDetailResponse(
        id=submission.id,
        attempt_number=attempt_number,
        user_id=student.id,
        student_name=student.full_name or student.email,
        student_email=student.email,
        group_id=group.id if group else None,
        group_name=group.name if group else None,
        lesson_id=lesson.id,
        lesson_title=lesson.title,
        task_id=step.id,
        task_title=step.title or f"Scratch step #{step.id}",
        task_content=step.content,
        task_type=step.scratch_task_type.value if step.scratch_task_type else None,
        status=submission.status,
        result=submission.result,
        score=submission.score,
        feedback=submission.feedback,
        reviewed_by_id=submission.reviewed_by_id,
        reviewed_by_name=(reviewer.full_name or reviewer.email) if reviewer else None,
        project_data=submission.project_data,
        created_at=submission.created_at,
        reviewed_at=submission.reviewed_at,
    )
