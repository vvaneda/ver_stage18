from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.course import (
    ContentStatus,
    Course,
    CourseModule,
    Lesson,
    LessonProgress,
    LessonProgressStatus,
    LessonStep,
)
from app.models.user import User, UserRole
from app.schemas.lesson import (
    LessonGoToStepRequest,
    LessonLearnResponse,
    LessonMetaResponse,
    LessonProgressResponse,
    LessonStepCreateRequest,
    LessonStepResponse,
    LessonStepUpdateRequest,
)

router = APIRouter(prefix="/lessons", tags=["lessons"])


def _sorted_steps(steps: list[LessonStep]) -> list[LessonStep]:
    return sorted(steps, key=lambda item: item.order)


def _get_teacher_lesson_or_404(db: Session, teacher: User, lesson_id: int) -> Lesson:
    lesson = db.scalar(
        select(Lesson)
        .join(CourseModule, CourseModule.id == Lesson.module_id)
        .join(Course, Course.id == CourseModule.course_id)
        .where(Lesson.id == lesson_id, Course.author_id == teacher.id)
    )
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")
    return lesson


def _get_student_published_lesson_or_404(db: Session, lesson_id: int) -> Lesson:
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
    return lesson


def _build_learn_response(
    lesson: Lesson,
    steps: list[LessonStep],
    progress: LessonProgress | None,
) -> LessonLearnResponse:
    ordered_steps = _sorted_steps(steps)
    total_steps = len(ordered_steps)

    if progress is None:
        return LessonLearnResponse(
            lesson_id=lesson.id,
            lesson_title=lesson.title,
            total_steps=total_steps,
            status="not_started",
            current_step_index=0,
            completed_steps_count=0,
            current_step=None,
            steps=[LessonStepResponse.model_validate(step) for step in ordered_steps],
        )

    current_step_index = progress.current_step_index
    if total_steps > 0 and current_step_index > total_steps - 1:
        current_step_index = total_steps - 1

    current_step = ordered_steps[current_step_index] if total_steps > 0 else None

    completed_steps_count = max(0, min(progress.completed_steps_count, total_steps))
    effective_status = (
        LessonProgressStatus.COMPLETED.value
        if total_steps > 0 and completed_steps_count >= total_steps
        else LessonProgressStatus.IN_PROGRESS.value
    )

    return LessonLearnResponse(
        lesson_id=lesson.id,
        lesson_title=lesson.title,
        total_steps=total_steps,
        status=effective_status,
        current_step_index=current_step_index,
        completed_steps_count=completed_steps_count,
        current_step=LessonStepResponse.model_validate(current_step) if current_step else None,
        steps=[LessonStepResponse.model_validate(step) for step in ordered_steps],
    )


def _serialize_progress(progress: LessonProgress, total_steps: int) -> LessonProgressResponse:
    completed_steps_count = max(0, min(progress.completed_steps_count, total_steps))
    completed = total_steps > 0 and completed_steps_count >= total_steps
    status_value = LessonProgressStatus.COMPLETED if completed else LessonProgressStatus.IN_PROGRESS

    if progress.status != status_value:
        progress.status = status_value

    return LessonProgressResponse(
        lesson_id=progress.lesson_id,
        status=status_value,
        current_step_index=progress.current_step_index,
        completed_steps_count=completed_steps_count,
        total_steps=total_steps,
        completed=completed,
    )


@router.get("/{lesson_id}", response_model=LessonMetaResponse)
def get_lesson_meta(
    lesson_id: int,
    user: User = Depends(require_roles(UserRole.TEACHER, UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonMetaResponse:
    if user.role == UserRole.TEACHER:
        lesson = _get_teacher_lesson_or_404(db, user, lesson_id)
    else:
        lesson = _get_student_published_lesson_or_404(db, lesson_id)

    return LessonMetaResponse(id=lesson.id, title=lesson.title)


@router.post("/{lesson_id}/steps", response_model=LessonStepResponse, status_code=status.HTTP_201_CREATED)
def create_lesson_step(
    lesson_id: int,
    payload: LessonStepCreateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> LessonStepResponse:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)

    step = LessonStep(
        lesson_id=lesson_id,
        title=payload.title,
        block_type=payload.block_type,
        content=payload.content,
        media_url=payload.media_url,
        media_size=payload.media_size,
        order=payload.order,
    )

    db.add(step)
    db.commit()
    db.refresh(step)

    return LessonStepResponse.model_validate(step)


@router.get("/{lesson_id}/steps", response_model=list[LessonStepResponse])
def list_lesson_steps(
    lesson_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> list[LessonStepResponse]:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)

    steps = db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all()
    return [LessonStepResponse.model_validate(step) for step in _sorted_steps(steps)]


@router.patch("/{lesson_id}/steps/{step_id}", response_model=LessonStepResponse)
def update_lesson_step(
    lesson_id: int,
    step_id: int,
    payload: LessonStepUpdateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> LessonStepResponse:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)

    step = db.scalar(select(LessonStep).where(LessonStep.id == step_id, LessonStep.lesson_id == lesson_id))
    if step is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Step not found")

    if payload.title is not None:
        step.title = payload.title
    if payload.block_type is not None:
        step.block_type = payload.block_type
    if payload.content is not None:
        step.content = payload.content
    if payload.media_url is not None:
        step.media_url = payload.media_url
    if payload.media_size is not None:
        step.media_size = payload.media_size
    if payload.order is not None:
        step.order = payload.order

    db.add(step)
    db.commit()
    db.refresh(step)

    return LessonStepResponse.model_validate(step)


@router.delete("/{lesson_id}/steps/{step_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lesson_step(
    lesson_id: int,
    step_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> Response:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)

    step = db.scalar(select(LessonStep).where(LessonStep.id == step_id, LessonStep.lesson_id == lesson_id))
    if step is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Step not found")

    db.delete(step)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{lesson_id}/learn", response_model=LessonLearnResponse)
def get_lesson_learning_state(
    lesson_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonLearnResponse:
    lesson = _get_student_published_lesson_or_404(db, lesson_id)

    steps = db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all()
    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )

    return _build_learn_response(lesson, list(steps), progress)


@router.post("/{lesson_id}/start", response_model=LessonProgressResponse)
def start_lesson(
    lesson_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonProgressResponse:
    _get_student_published_lesson_or_404(db, lesson_id)

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    total_steps = len(steps)
    if total_steps == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson has no steps")

    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )

    if progress is None:
        progress = LessonProgress(
            lesson_id=lesson_id,
            student_id=student.id,
            status=LessonProgressStatus.IN_PROGRESS,
            current_step_index=0,
            completed_steps_count=0,
        )
    else:
        progress.current_step_index = max(0, min(progress.current_step_index, total_steps - 1))

    db.add(progress)
    db.commit()
    db.refresh(progress)

    return _serialize_progress(progress, total_steps)


@router.post("/{lesson_id}/next", response_model=LessonProgressResponse)
def go_to_next_step(
    lesson_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonProgressResponse:
    _get_student_published_lesson_or_404(db, lesson_id)

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    total_steps = len(steps)
    if total_steps == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson has no steps")

    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )
    if progress is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson is not started")

    progress.current_step_index = max(0, min(progress.current_step_index, total_steps - 1))

    if progress.current_step_index >= total_steps - 1:
        progress.completed_steps_count = total_steps
        progress.completed_at = progress.completed_at or datetime.now(UTC)
    else:
        progress.completed_steps_count = max(progress.completed_steps_count, progress.current_step_index + 1)
        progress.current_step_index += 1
        progress.status = LessonProgressStatus.IN_PROGRESS

    db.add(progress)
    db.commit()
    db.refresh(progress)

    return _serialize_progress(progress, total_steps)


@router.post("/{lesson_id}/previous", response_model=LessonProgressResponse)
def go_to_previous_step(
    lesson_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonProgressResponse:
    _get_student_published_lesson_or_404(db, lesson_id)

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    total_steps = len(steps)
    if total_steps == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson has no steps")

    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )
    if progress is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson is not started")

    progress.current_step_index = max(0, min(progress.current_step_index, total_steps - 1))
    if progress.current_step_index > 0:
        progress.current_step_index -= 1

    db.add(progress)
    db.commit()
    db.refresh(progress)

    return _serialize_progress(progress, total_steps)


@router.post("/{lesson_id}/go-to", response_model=LessonProgressResponse)
def go_to_step(
    lesson_id: int,
    payload: LessonGoToStepRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonProgressResponse:
    _get_student_published_lesson_or_404(db, lesson_id)

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    total_steps = len(steps)
    if total_steps == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson has no steps")

    if payload.step_index > total_steps - 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Step index out of range")

    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )
    if progress is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson is not started")

    progress.current_step_index = payload.step_index
    db.add(progress)
    db.commit()
    db.refresh(progress)

    return _serialize_progress(progress, total_steps)
