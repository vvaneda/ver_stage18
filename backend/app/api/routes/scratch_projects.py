from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.course import ContentStatus, Course, CourseModule, Lesson, LessonStep, ScratchTaskType, StepBlockType
from app.models.scratch_project import ScratchProject
from app.models.scratch_submission import ScratchSubmission, ScratchSubmissionResult, ScratchSubmissionStatus
from app.models.user import User, UserRole
from app.schemas.scratch import (
    ScratchProjectResponse,
    ScratchProjectSaveRequest,
    ScratchSubmissionCreateRequest,
    ScratchSubmissionResponse,
    ScratchValidationSummary,
)
from app.services.gamification import apply_submission_xp
from app.services.achievements import AchievementEvent, process_user_achievement_event
from app.services.engagement_events import EngagementEventType, track_engagement_event
from app.services.progress import get_course_and_module_for_lesson, is_lesson_unlocked_for_student
from app.services.scratch_validation import ScratchStructuralValidator, ScratchValidationRules
from app.services.scratch_template import build_default_scratch_project

router = APIRouter(prefix="/lessons", tags=["scratch-projects"])


def _get_student_published_lesson_or_404(db: Session, lesson_id: int, student_id: int) -> Lesson:
    lesson = db.scalar(
        select(Lesson)
        .join(CourseModule, CourseModule.id == Lesson.module_id)
        .join(Course, Course.id == CourseModule.course_id)
        .where(
            Lesson.id == lesson_id,
            Course.status == ContentStatus.PUBLISHED,
            CourseModule.status == ContentStatus.PUBLISHED,
            Lesson.status == ContentStatus.PUBLISHED,
        )
    )
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    context = get_course_and_module_for_lesson(db, lesson.id)
    if context is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    course, _, _ = context
    if not is_lesson_unlocked_for_student(db, lesson.id, student_id, course.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lesson is locked")

    return lesson


def _get_scratch_step_or_404(db: Session, lesson_id: int, step_id: int) -> LessonStep:
    step = db.scalar(
        select(LessonStep).where(
            LessonStep.id == step_id,
            LessonStep.lesson_id == lesson_id,
            LessonStep.block_type == StepBlockType.SCRATCH,
        )
    )
    if step is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scratch step not found")
    return step


def _create_submission(
    db: Session,
    user_id: int,
    task_id: int,
    project_json: dict,
    status_value: ScratchSubmissionStatus,
    result: ScratchSubmissionResult | None = None,
    feedback: str | None = None,
    event_type: EngagementEventType | None = None,
    group_id: int | None = None,
    lesson_id: int | None = None,
) -> ScratchSubmission:
    submission = ScratchSubmission(
        user_id=user_id,
        task_id=task_id,
        project_data=project_json,
        status=status_value,
        result=result,
        feedback=feedback,
    )
    db.add(submission)
    db.flush()
    if event_type is not None:
        track_engagement_event(
            db,
            user_id=user_id,
            event_type=event_type,
            group_id=group_id,
            lesson_id=lesson_id,
            step_id=task_id,
            submission_id=submission.id,
        )
    db.commit()
    db.refresh(submission)
    return submission


def _latest_submission(db: Session, user_id: int, task_id: int) -> ScratchSubmission | None:
    return db.scalar(
        select(ScratchSubmission)
        .where(ScratchSubmission.user_id == user_id, ScratchSubmission.task_id == task_id)
        .order_by(desc(ScratchSubmission.created_at), desc(ScratchSubmission.id))
    )


def _latest_visible_submission(db: Session, user_id: int, task_id: int) -> ScratchSubmission | None:
    # Prefer non-draft records so the student sees reviewed/submitted result
    # instead of a newer autosaved draft.
    visible = db.scalar(
        select(ScratchSubmission)
        .where(
            ScratchSubmission.user_id == user_id,
            ScratchSubmission.task_id == task_id,
            ScratchSubmission.status != ScratchSubmissionStatus.DRAFT,
        )
        .order_by(desc(ScratchSubmission.created_at), desc(ScratchSubmission.id))
    )
    if visible is not None:
        return visible
    return _latest_submission(db, user_id, task_id)


def _submission_attempt_number(db: Session, submission: ScratchSubmission) -> int:
    attempts = list(
        db.scalars(
            select(ScratchSubmission)
            .where(
                ScratchSubmission.user_id == submission.user_id,
                ScratchSubmission.task_id == submission.task_id,
            )
            .order_by(ScratchSubmission.created_at.asc(), ScratchSubmission.id.asc())
        ).all()
    )
    for index, item in enumerate(attempts, start=1):
        if item.id == submission.id:
            return index
    return len(attempts)


def _serialize_submission_with_attempt(db: Session, submission: ScratchSubmission) -> ScratchSubmissionResponse:
    response = ScratchSubmissionResponse.model_validate(submission)
    response.attempt_number = _submission_attempt_number(db, submission)
    return response


@router.get("/{lesson_id}/scratch-steps/{step_id}/project", response_model=ScratchProjectResponse)
def get_scratch_project(
    lesson_id: int,
    step_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> ScratchProjectResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)
    _get_scratch_step_or_404(db, lesson_id, step_id)

    project = db.scalar(
        select(ScratchProject).where(
            ScratchProject.lesson_step_id == step_id,
            ScratchProject.student_id == student.id,
        )
    )
    if project is None:
        return ScratchProjectResponse(
            lesson_id=lesson_id,
            lesson_step_id=step_id,
            student_id=student.id,
            source="template",
            project_json=build_default_scratch_project(),
        )

    return ScratchProjectResponse(
        lesson_id=project.lesson_id,
        lesson_step_id=project.lesson_step_id,
        student_id=project.student_id,
        source="saved",
        project_json=project.project_json,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.put("/{lesson_id}/scratch-steps/{step_id}/project", response_model=ScratchProjectResponse)
def save_scratch_project(
    lesson_id: int,
    step_id: int,
    payload: ScratchProjectSaveRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> ScratchProjectResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)
    _get_scratch_step_or_404(db, lesson_id, step_id)

    project = db.scalar(
        select(ScratchProject).where(
            ScratchProject.lesson_step_id == step_id,
            ScratchProject.student_id == student.id,
        )
    )
    if project is None:
        project = ScratchProject(
            lesson_id=lesson_id,
            lesson_step_id=step_id,
            student_id=student.id,
            project_json=payload.project_json,
        )
    else:
        project.project_json = payload.project_json

    db.add(project)
    db.commit()
    db.refresh(project)

    return ScratchProjectResponse(
        lesson_id=project.lesson_id,
        lesson_step_id=project.lesson_step_id,
        student_id=project.student_id,
        source="saved",
        project_json=project.project_json,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.get(
    "/{lesson_id}/scratch-steps/{step_id}/submission/latest",
    response_model=ScratchSubmissionResponse | None,
)
def get_latest_scratch_submission(
    lesson_id: int,
    step_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> ScratchSubmissionResponse | None:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)
    _get_scratch_step_or_404(db, lesson_id, step_id)
    submission = _latest_visible_submission(db, student.id, step_id)
    return _serialize_submission_with_attempt(db, submission) if submission else None


@router.get(
    "/{lesson_id}/scratch-steps/{step_id}/submissions/history",
    response_model=list[ScratchSubmissionResponse],
)
def get_student_submission_history(
    lesson_id: int,
    step_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> list[ScratchSubmissionResponse]:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)
    _get_scratch_step_or_404(db, lesson_id, step_id)
    items = list(
        db.scalars(
            select(ScratchSubmission)
            .where(
                ScratchSubmission.user_id == student.id,
                ScratchSubmission.task_id == step_id,
            )
            .order_by(ScratchSubmission.created_at.desc(), ScratchSubmission.id.desc())
        ).all()
    )
    return [_serialize_submission_with_attempt(db, item) for item in items]


@router.post(
    "/{lesson_id}/scratch-steps/{step_id}/submission/draft",
    response_model=ScratchSubmissionResponse,
)
def save_submission_draft(
    lesson_id: int,
    step_id: int,
    payload: ScratchSubmissionCreateRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> ScratchSubmissionResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)
    _get_scratch_step_or_404(db, lesson_id, step_id)
    submission = _create_submission(
        db=db,
        user_id=student.id,
        task_id=step_id,
        project_json=payload.project_json,
        status_value=ScratchSubmissionStatus.DRAFT,
        event_type=EngagementEventType.SCRATCH_DRAFT,
        group_id=student.group_id,
        lesson_id=lesson_id,
    )
    return _serialize_submission_with_attempt(db, submission)


@router.post(
    "/{lesson_id}/scratch-steps/{step_id}/check",
    response_model=ScratchSubmissionResponse,
)
def check_structural_submission(
    lesson_id: int,
    step_id: int,
    payload: ScratchSubmissionCreateRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> ScratchSubmissionResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)
    step = _get_scratch_step_or_404(db, lesson_id, step_id)
    if step.scratch_task_type != ScratchTaskType.STRUCTURAL:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Task type is not structural")

    raw_rules = step.scratch_rules if isinstance(step.scratch_rules, dict) else {}
    rules = ScratchValidationRules(
        required_blocks=[
            str(item).strip()
            for item in raw_rules.get("required_blocks", [])
            if isinstance(item, str) and item.strip()
        ],
        required_events=[
            str(item).strip()
            for item in raw_rules.get("required_events", ["event_whenflagclicked"])
            if isinstance(item, str) and item.strip()
        ],
        require_loop=bool(raw_rules.get("require_loop", False)),
    )
    validator = ScratchStructuralValidator()
    validation = validator.validate(payload.project_json, rules)
    detailed_feedback = (
        "Проверка не пройдена.\n"
        + "\n".join(f"- {error}" for error in validation.errors)
        + "\nСовет: проверь список обязательных блоков и повтори попытку."
        if validation.errors
        else "Проверка пройдена. Отличная работа!"
    )
    submission = _create_submission(
        db=db,
        user_id=student.id,
        task_id=step_id,
        project_json=payload.project_json,
        status_value=ScratchSubmissionStatus.CHECKED,
        result=ScratchSubmissionResult.PASS if validation.passed else ScratchSubmissionResult.FAIL,
        feedback=detailed_feedback,
        event_type=EngagementEventType.SCRATCH_CHECK_PASS if validation.passed else EngagementEventType.SCRATCH_CHECK_FAIL,
        group_id=student.group_id,
        lesson_id=lesson_id,
    )
    attempt_number = _submission_attempt_number(db, submission)
    apply_submission_xp(
        db=db,
        submission=submission,
        task_type=step.scratch_task_type,
        attempt_number=attempt_number,
    )
    if validation.passed:
        process_user_achievement_event(
            db=db,
            user=student,
            event=AchievementEvent.SCRATCH_SUCCESS,
        )
    db.commit()

    return ScratchSubmissionResponse(
        id=submission.id,
        user_id=submission.user_id,
        task_id=submission.task_id,
        status=submission.status,
        result=submission.result,
        feedback=submission.feedback,
        created_at=submission.created_at,
        attempt_number=attempt_number,
        validation=ScratchValidationSummary(
            passed=validation.passed,
            errors=validation.errors,
            required_blocks=rules.required_blocks,
            required_events=rules.required_events,
            require_loop=rules.require_loop,
            found_blocks=validation.found_blocks,
        ),
    )


@router.post(
    "/{lesson_id}/scratch-steps/{step_id}/submit",
    response_model=ScratchSubmissionResponse,
)
def submit_creative_submission(
    lesson_id: int,
    step_id: int,
    payload: ScratchSubmissionCreateRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> ScratchSubmissionResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)
    step = _get_scratch_step_or_404(db, lesson_id, step_id)
    if step.scratch_task_type not in (None, ScratchTaskType.CREATIVE):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Task type is not creative")

    submission = _create_submission(
        db=db,
        user_id=student.id,
        task_id=step_id,
        project_json=payload.project_json,
        status_value=ScratchSubmissionStatus.SUBMITTED,
        result=ScratchSubmissionResult.NEEDS_REVIEW,
        feedback="Работа отправлена учителю и ожидает проверки.",
        event_type=EngagementEventType.SCRATCH_SUBMITTED,
        group_id=student.group_id,
        lesson_id=lesson_id,
    )
    return _serialize_submission_with_attempt(db, submission)
