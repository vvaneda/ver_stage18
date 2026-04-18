import os
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import func, select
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
    LessonQuiz,
    LessonQuizAttempt,
    LessonQuizOption,
    LessonStep,
    ScratchTaskType,
    StepBlockType,
    TaskProgress,
    TaskProgressStatus,
)
from app.models.scratch_submission import ScratchSubmission, ScratchSubmissionResult
from app.models.user import User, UserRole
from app.schemas.lesson import (
    LessonGoToStepRequest,
    LessonLearnResponse,
    LessonMetaResponse,
    LessonProgressResponse,
    LessonQuizCreateRequest,
    LessonQuizStudentResponse,
    LessonQuizSubmitRequest,
    LessonQuizSubmitResponse,
    LessonQuizTeacherResponse,
    LessonQuizUpdateRequest,
    LessonStepCreateRequest,
    LessonStepResponse,
    LessonStepUpdateRequest,
    QuizOptionStudentResponse,
    QuizOptionTeacherResponse,
    ScratchValidationRules,
)
from app.services.progress import (
    calculate_percent,
    get_course_and_module_for_lesson,
    is_lesson_unlocked_for_student,
    recalculate_course_progress,
    recalculate_lesson_progress,
    upsert_task_progress,
)
from app.services.gamification import apply_content_step_xp, apply_quiz_xp
from app.services.achievements import AchievementEvent, process_user_achievement_event
from app.services.engagement_events import EngagementEventType, track_engagement_event

router = APIRouter(prefix="/lessons", tags=["lessons"])
MAX_SCRATCH_STEPS_PER_LESSON = 10
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", "./uploads")).resolve()
LESSON_UPLOAD_DIR = MEDIA_ROOT / "lesson-media"
LESSON_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _sorted_steps(steps: list[LessonStep]) -> list[LessonStep]:
    return sorted(steps, key=lambda item: item.order)


def _sorted_quizzes(quizzes: list[LessonQuiz]) -> list[LessonQuiz]:
    return sorted(quizzes, key=lambda item: item.order)


def _sorted_options(options: list[LessonQuizOption]) -> list[LessonQuizOption]:
    return sorted(options, key=lambda item: item.order)


def _ordered_lesson_items(steps: list[LessonStep], quizzes: list[LessonQuiz]) -> list[tuple[str, int, int]]:
    items: list[tuple[str, int, int]] = []
    for step in steps:
        items.append(("step", step.order, step.id))
    for quiz in quizzes:
        items.append(("quiz", quiz.order, quiz.id))
    return sorted(items, key=lambda item: (item[1], 0 if item[0] == "step" else 1, item[2]))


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


def _count_total_quizzes(db: Session, lesson_id: int) -> int:
    count = db.scalar(select(func.count(LessonQuiz.id)).where(LessonQuiz.lesson_id == lesson_id))
    return int(count or 0)


def _count_completed_tasks(db: Session, lesson_id: int, student_id: int) -> int:
    passed = db.scalar(
        select(func.count(TaskProgress.id)).where(
            TaskProgress.lesson_id == lesson_id,
            TaskProgress.student_id == student_id,
            TaskProgress.status == TaskProgressStatus.COMPLETED,
        )
    )
    return int(passed or 0)


def _build_learn_response(
    lesson: Lesson,
    steps: list[LessonStep],
    quizzes: list[LessonQuiz],
    progress: LessonProgress | None,
    total_quizzes: int,
    completed_tasks_count: int,
) -> LessonLearnResponse:
    ordered_steps = _sorted_steps(steps)
    ordered_quizzes = _sorted_quizzes(quizzes)
    ordered_items = _ordered_lesson_items(ordered_steps, ordered_quizzes)
    total_steps = len(ordered_steps)
    total_items = len(ordered_items)

    if progress is None:
        return LessonLearnResponse(
            lesson_id=lesson.id,
            lesson_title=lesson.title,
            total_steps=total_steps,
            total_items=total_items,
            status="not_started",
            current_step_index=0,
            completed_steps_count=0,
            completed_items_count=0,
            total_quizzes=total_quizzes,
            completed_quizzes_count=0,
            progress_percent=0,
            task_progress_percent=0,
            current_item_type=ordered_items[0][0] if ordered_items else None,
            current_item_id=ordered_items[0][2] if ordered_items else None,
            current_step=None,
            current_quiz=None,
            steps=[LessonStepResponse.model_validate(step) for step in ordered_steps],
        )

    current_step_index = progress.current_step_index
    if total_items > 0 and current_step_index > total_items - 1:
        current_step_index = total_items - 1

    completed_steps_count = max(0, min(progress.completed_steps_count, total_steps))
    completed_quizzes_count = max(0, min(completed_tasks_count, total_quizzes))
    completed_items_count = max(0, min(completed_steps_count + completed_quizzes_count, total_items))

    steps_completed = total_steps > 0 and completed_steps_count >= total_steps
    quizzes_completed = total_quizzes == 0 or completed_quizzes_count >= total_quizzes
    effective_status = LessonProgressStatus.COMPLETED.value if steps_completed and quizzes_completed else LessonProgressStatus.IN_PROGRESS.value
    task_progress_percent = 100 if total_quizzes == 0 else calculate_percent(completed_quizzes_count, total_quizzes)
    lesson_progress_percent = int((calculate_percent(completed_steps_count, total_steps) + task_progress_percent) / 2)
    current_item_type = ordered_items[current_step_index][0] if total_items > 0 else None
    current_item_id = ordered_items[current_step_index][2] if total_items > 0 else None
    step_by_id = {step.id: step for step in ordered_steps}
    quiz_by_id = {quiz.id: quiz for quiz in ordered_quizzes}
    current_step = step_by_id.get(current_item_id) if current_item_type == "step" else None
    current_quiz_obj = quiz_by_id.get(current_item_id) if current_item_type == "quiz" else None

    return LessonLearnResponse(
        lesson_id=lesson.id,
        lesson_title=lesson.title,
        total_steps=total_steps,
        total_items=total_items,
        status=effective_status,
        current_step_index=current_step_index,
        completed_steps_count=completed_steps_count,
        completed_items_count=completed_items_count,
        total_quizzes=total_quizzes,
        completed_quizzes_count=completed_quizzes_count,
        progress_percent=lesson_progress_percent,
        task_progress_percent=task_progress_percent,
        current_item_type=current_item_type,
        current_item_id=current_item_id,
        current_step=LessonStepResponse.model_validate(current_step) if current_step else None,
        current_quiz=LessonQuizStudentResponse(
            id=current_quiz_obj.id,
            lesson_id=current_quiz_obj.lesson_id,
            question=current_quiz_obj.question,
            hint=current_quiz_obj.hint,
            image_url=current_quiz_obj.image_url,
            order=current_quiz_obj.order,
            options=[QuizOptionStudentResponse.model_validate(item) for item in _sorted_options(list(current_quiz_obj.options))],
            attempts_count=0,
            passed=False,
            last_result=None,
            last_selected_option_id=None,
            correct_option_id=None,
            last_selected_option_ids=[],
            correct_option_ids=None,
        )
        if current_quiz_obj
        else None,
        steps=[LessonStepResponse.model_validate(step) for step in ordered_steps],
    )


def _serialize_progress(
    progress: LessonProgress,
    total_steps: int,
    total_quizzes: int,
    completed_tasks_count: int,
) -> LessonProgressResponse:
    recalculate_lesson_progress(
        progress,
        total_steps=total_steps,
        completed_steps_count=progress.completed_steps_count,
        total_tasks=total_quizzes,
        completed_tasks_count=completed_tasks_count,
    )
    completed = progress.status == LessonProgressStatus.COMPLETED

    return LessonProgressResponse(
        lesson_id=progress.lesson_id,
        status=progress.status,
        current_step_index=progress.current_step_index,
        completed_steps_count=progress.completed_steps_count,
        completed_quizzes_count=progress.completed_quizzes_count,
        progress_percent=progress.progress_percent,
        total_steps=total_steps,
        total_quizzes=total_quizzes,
        completed=completed,
    )


def _serialize_teacher_quiz(quiz: LessonQuiz) -> LessonQuizTeacherResponse:
    ordered_options = _sorted_options(list(quiz.options))
    return LessonQuizTeacherResponse(
        id=quiz.id,
        lesson_id=quiz.lesson_id,
        question=quiz.question,
        hint=quiz.hint,
        image_url=quiz.image_url,
        order=quiz.order,
        options=[QuizOptionTeacherResponse.model_validate(option) for option in ordered_options],
    )


def _validate_quiz_options(options: list[LessonQuizOption] | list[dict]) -> None:
    correct_count = 0
    for option in options:
        is_correct = option["is_correct"] if isinstance(option, dict) else option.is_correct
        if is_correct:
            correct_count += 1

    if correct_count < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Quiz must contain at least one correct option",
        )


def _count_scratch_steps(db: Session, lesson_id: int) -> int:
    count = db.scalar(
        select(func.count(LessonStep.id)).where(
            LessonStep.lesson_id == lesson_id,
            LessonStep.block_type == StepBlockType.SCRATCH,
        )
    )
    return int(count or 0)


def _default_structural_rules() -> dict:
    return {
        "required_blocks": [],
        "required_events": ["event_whenflagclicked"],
        "require_loop": False,
    }


def _normalize_structural_rules(rules: ScratchValidationRules | None) -> dict:
    payload = rules.model_dump() if rules is not None else _default_structural_rules()
    required_blocks = sorted({item.strip() for item in payload.get("required_blocks", []) if item and item.strip()})
    required_events = sorted({item.strip() for item in payload.get("required_events", []) if item and item.strip()})
    return {
        "required_blocks": required_blocks,
        "required_events": required_events,
        "require_loop": bool(payload.get("require_loop", False)),
    }


def _resolve_scratch_metadata_for_create(payload: LessonStepCreateRequest) -> tuple[ScratchTaskType | None, dict | None]:
    if payload.block_type != StepBlockType.SCRATCH:
        if payload.scratch_task_type is not None or payload.scratch_rules is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Scratch metadata is allowed only for scratch steps",
            )
        return None, None

    task_type = payload.scratch_task_type or ScratchTaskType.CREATIVE
    rules = _normalize_structural_rules(payload.scratch_rules) if task_type == ScratchTaskType.STRUCTURAL else None
    return task_type, rules


def _validate_scratch_steps_limit_for_create(db: Session, lesson_id: int, block_type: StepBlockType) -> None:
    if block_type != StepBlockType.SCRATCH:
        return
    if _count_scratch_steps(db, lesson_id) >= MAX_SCRATCH_STEPS_PER_LESSON:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Lesson can contain up to {MAX_SCRATCH_STEPS_PER_LESSON} scratch steps",
        )


def _validate_scratch_steps_limit_for_update(
    db: Session,
    lesson_id: int,
    current_step: LessonStep,
    next_block_type: StepBlockType | None,
) -> None:
    if next_block_type is None or next_block_type == current_step.block_type:
        return
    if next_block_type != StepBlockType.SCRATCH:
        return
    if _count_scratch_steps(db, lesson_id) >= MAX_SCRATCH_STEPS_PER_LESSON:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Lesson can contain up to {MAX_SCRATCH_STEPS_PER_LESSON} scratch steps",
        )


def _is_scratch_step_passed(db: Session, student_id: int, step_id: int) -> bool:
    passed = db.scalar(
        select(func.count(ScratchSubmission.id)).where(
            ScratchSubmission.user_id == student_id,
            ScratchSubmission.task_id == step_id,
            ScratchSubmission.result == ScratchSubmissionResult.PASS,
        )
    )
    return bool(int(passed or 0))


def _resolve_scratch_metadata_for_update(
    current_step: LessonStep,
    payload: LessonStepUpdateRequest,
) -> tuple[ScratchTaskType | None, dict | None]:
    next_block_type = payload.block_type or current_step.block_type
    if next_block_type != StepBlockType.SCRATCH:
        if payload.scratch_task_type is not None or payload.scratch_rules is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Scratch metadata is allowed only for scratch steps",
            )
        return None, None

    next_task_type = payload.scratch_task_type or current_step.scratch_task_type or ScratchTaskType.CREATIVE
    if next_task_type == ScratchTaskType.STRUCTURAL:
        existing_rules = (
            ScratchValidationRules.model_validate(current_step.scratch_rules)
            if isinstance(current_step.scratch_rules, dict)
            else None
        )
        rules = _normalize_structural_rules(payload.scratch_rules if payload.scratch_rules is not None else existing_rules)
        return next_task_type, rules

    return next_task_type, None


@router.get("/{lesson_id}", response_model=LessonMetaResponse)
def get_lesson_meta(
    lesson_id: int,
    user: User = Depends(require_roles(UserRole.TEACHER, UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonMetaResponse:
    if user.role == UserRole.TEACHER:
        lesson = _get_teacher_lesson_or_404(db, user, lesson_id)
    else:
        lesson = _get_student_published_lesson_or_404(db, lesson_id, user.id)

    return LessonMetaResponse(id=lesson.id, title=lesson.title)


@router.post("/{lesson_id}/steps", response_model=LessonStepResponse, status_code=status.HTTP_201_CREATED)
def create_lesson_step(
    lesson_id: int,
    payload: LessonStepCreateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> LessonStepResponse:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)
    _validate_scratch_steps_limit_for_create(db, lesson_id, payload.block_type)
    scratch_task_type, scratch_rules = _resolve_scratch_metadata_for_create(payload)

    step = LessonStep(
        lesson_id=lesson_id,
        title=payload.title,
        block_type=payload.block_type,
        content=payload.content,
        scratch_task_type=scratch_task_type,
        scratch_rules=scratch_rules,
        media_url=payload.media_url,
        media_size=payload.media_size,
        order=payload.order,
    )

    db.add(step)
    db.commit()
    db.refresh(step)

    return LessonStepResponse.model_validate(step)


@router.post("/{lesson_id}/steps/media")
async def upload_lesson_step_media(
    lesson_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
    file: UploadFile = File(...),
) -> dict[str, str]:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)
    content_type = (file.content_type or "").lower()
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Only image files are allowed")

    suffix = Path(file.filename or "").suffix.lower() or ".bin"
    filename = f"{uuid4().hex}{suffix}"
    destination = LESSON_UPLOAD_DIR / filename
    payload = await file.read()
    destination.write_bytes(payload)
    return {"url": f"/media/lesson-media/{filename}"}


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
    _validate_scratch_steps_limit_for_update(db, lesson_id, step, payload.block_type)
    scratch_task_type, scratch_rules = _resolve_scratch_metadata_for_update(step, payload)

    if payload.title is not None:
        step.title = payload.title
    if payload.block_type is not None:
        step.block_type = payload.block_type
    if payload.content is not None:
        step.content = payload.content
    step.scratch_task_type = scratch_task_type
    step.scratch_rules = scratch_rules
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


@router.post("/{lesson_id}/quizzes", response_model=LessonQuizTeacherResponse, status_code=status.HTTP_201_CREATED)
def create_lesson_quiz(
    lesson_id: int,
    payload: LessonQuizCreateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> LessonQuizTeacherResponse:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)

    options_payload = [item.model_dump() for item in payload.options]
    _validate_quiz_options(options_payload)

    quiz = LessonQuiz(
        lesson_id=lesson_id,
        question=payload.question,
        hint=payload.hint,
        image_url=payload.image_url,
        order=payload.order,
    )
    quiz.options = [
        LessonQuizOption(text=item["text"], is_correct=item["is_correct"], order=item["order"])
        for item in options_payload
    ]

    db.add(quiz)
    db.commit()
    db.refresh(quiz)

    return _serialize_teacher_quiz(quiz)


@router.get("/{lesson_id}/quizzes/manage", response_model=list[LessonQuizTeacherResponse])
def list_lesson_quizzes_for_teacher(
    lesson_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> list[LessonQuizTeacherResponse]:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)

    quizzes = db.scalars(select(LessonQuiz).where(LessonQuiz.lesson_id == lesson_id)).all()
    return [_serialize_teacher_quiz(quiz) for quiz in _sorted_quizzes(list(quizzes))]


@router.patch("/{lesson_id}/quizzes/{quiz_id}", response_model=LessonQuizTeacherResponse)
def update_lesson_quiz(
    lesson_id: int,
    quiz_id: int,
    payload: LessonQuizUpdateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> LessonQuizTeacherResponse:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)

    quiz = db.scalar(select(LessonQuiz).where(LessonQuiz.id == quiz_id, LessonQuiz.lesson_id == lesson_id))
    if quiz is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found")

    if payload.question is not None:
        quiz.question = payload.question
    if payload.hint is not None:
        quiz.hint = payload.hint
    if payload.image_url is not None:
        quiz.image_url = payload.image_url
    if payload.order is not None:
        quiz.order = payload.order

    if payload.options is not None:
        options_payload = [item.model_dump() for item in payload.options]
        _validate_quiz_options(options_payload)
        quiz.options = [
            LessonQuizOption(text=item["text"], is_correct=item["is_correct"], order=item["order"])
            for item in options_payload
        ]

    db.add(quiz)
    db.commit()
    db.refresh(quiz)

    return _serialize_teacher_quiz(quiz)


@router.delete("/{lesson_id}/quizzes/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lesson_quiz(
    lesson_id: int,
    quiz_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> Response:
    _get_teacher_lesson_or_404(db, teacher, lesson_id)

    quiz = db.scalar(select(LessonQuiz).where(LessonQuiz.id == quiz_id, LessonQuiz.lesson_id == lesson_id))
    if quiz is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found")

    db.delete(quiz)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{lesson_id}/quizzes", response_model=list[LessonQuizStudentResponse])
def list_lesson_quizzes_for_student(
    lesson_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> list[LessonQuizStudentResponse]:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)

    quizzes = list(db.scalars(select(LessonQuiz).where(LessonQuiz.lesson_id == lesson_id)).all())
    quiz_ids = [quiz.id for quiz in quizzes]

    attempts_by_quiz: dict[int, list[LessonQuizAttempt]] = {}
    if quiz_ids:
        attempts = db.scalars(
            select(LessonQuizAttempt)
            .where(LessonQuizAttempt.student_id == student.id, LessonQuizAttempt.quiz_id.in_(quiz_ids))
            .order_by(LessonQuizAttempt.attempt_number)
        ).all()
        for attempt in attempts:
            attempts_by_quiz.setdefault(attempt.quiz_id, []).append(attempt)

    response: list[LessonQuizStudentResponse] = []
    for quiz in _sorted_quizzes(quizzes):
        quiz_attempts = attempts_by_quiz.get(quiz.id, [])
        last_attempt = quiz_attempts[-1] if quiz_attempts else None
        passed = any(item.is_correct for item in quiz_attempts)
        correct_option_ids = [item.id for item in _sorted_options(list(quiz.options)) if item.is_correct]
        last_selected_option_ids = (
            [last_attempt.selected_option_id] if last_attempt and last_attempt.selected_option_id is not None else []
        )

        response.append(
            LessonQuizStudentResponse(
                id=quiz.id,
                lesson_id=quiz.lesson_id,
                question=quiz.question,
                hint=quiz.hint,
                image_url=quiz.image_url,
                order=quiz.order,
                options=[QuizOptionStudentResponse.model_validate(item) for item in _sorted_options(list(quiz.options))],
                attempts_count=len(quiz_attempts),
                passed=passed,
                last_result="correct" if last_attempt and last_attempt.is_correct else "incorrect" if last_attempt else None,
                last_selected_option_id=last_attempt.selected_option_id if last_attempt else None,
                last_selected_option_ids=last_selected_option_ids,
                correct_option_id=(correct_option_ids[0] if len(correct_option_ids) == 1 else None) if passed else None,
                correct_option_ids=correct_option_ids if passed else None,
            )
        )

    return response


@router.post("/{lesson_id}/quizzes/{quiz_id}/submit", response_model=LessonQuizSubmitResponse)
def submit_lesson_quiz(
    lesson_id: int,
    quiz_id: int,
    payload: LessonQuizSubmitRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonQuizSubmitResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)

    quiz = db.scalar(select(LessonQuiz).where(LessonQuiz.id == quiz_id, LessonQuiz.lesson_id == lesson_id))
    if quiz is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found")

    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )
    if progress is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson is not started")

    selected_option_ids = [int(item) for item in payload.selected_option_ids if int(item) > 0]
    if payload.selected_option_id is not None and payload.selected_option_id not in selected_option_ids:
        selected_option_ids.append(payload.selected_option_id)
    selected_option_ids = sorted(set(selected_option_ids))
    if not selected_option_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select at least one option")

    quiz_options = list(db.scalars(select(LessonQuizOption).where(LessonQuizOption.quiz_id == quiz.id)).all())
    option_ids = {item.id for item in quiz_options}
    if not set(selected_option_ids).issubset(option_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Option does not belong to this quiz")

    correct_option_ids = {item.id for item in quiz_options if item.is_correct}
    is_correct_answer = set(selected_option_ids) == correct_option_ids

    attempts_count = db.scalar(
        select(func.count(LessonQuizAttempt.id)).where(
            LessonQuizAttempt.quiz_id == quiz.id,
            LessonQuizAttempt.student_id == student.id,
        )
    )
    attempt_number = int(attempts_count or 0) + 1
    had_passed_before = bool(
        db.scalar(
            select(func.count(LessonQuizAttempt.id)).where(
                LessonQuizAttempt.quiz_id == quiz.id,
                LessonQuizAttempt.student_id == student.id,
                LessonQuizAttempt.is_correct.is_(True),
            )
        )
    )

    attempt = LessonQuizAttempt(
        lesson_id=lesson_id,
        quiz_id=quiz.id,
        student_id=student.id,
        selected_option_id=selected_option_ids[0],
        is_correct=is_correct_answer,
        attempt_number=attempt_number,
    )

    db.add(attempt)
    was_completed = progress.status == LessonProgressStatus.COMPLETED

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    total_steps = len(steps)
    total_quizzes = _count_total_quizzes(db, lesson_id)
    upsert_task_progress(
        db=db,
        student_id=student.id,
        lesson_id=lesson_id,
        quiz_id=quiz.id,
        is_correct=is_correct_answer,
    )
    if is_correct_answer:
        apply_quiz_xp(db, student.id, quiz.id)
        process_user_achievement_event(
            db=db,
            user=student,
            event=AchievementEvent.QUIZ_SUCCESS,
        )
    db.flush()
    completed_tasks_count = _count_completed_tasks(db, lesson_id, student.id)
    quiz_passed = had_passed_before or is_correct_answer

    lesson_progress = _serialize_progress(
        progress=progress,
        total_steps=total_steps,
        total_quizzes=total_quizzes,
        completed_tasks_count=completed_tasks_count,
    )
    if (not was_completed) and progress.status == LessonProgressStatus.COMPLETED:
        process_user_achievement_event(
            db=db,
            user=student,
            event=AchievementEvent.LESSON_COMPLETED,
        )
        track_engagement_event(
            db,
            user_id=student.id,
            event_type=EngagementEventType.LESSON_COMPLETED,
            group_id=student.group_id,
            lesson_id=lesson_id,
        )

    context = get_course_and_module_for_lesson(db, lesson_id)
    if context is not None:
        course, _, _ = context
        recalculate_course_progress(db, student.id, course.id)

    db.add(progress)
    db.commit()
    db.refresh(progress)

    hint = quiz.hint if (not is_correct_answer and attempt_number >= 2 and quiz.hint) else None

    track_engagement_event(
        db,
        user_id=student.id,
        event_type=EngagementEventType.QUIZ_ATTEMPT,
        group_id=student.group_id,
        lesson_id=lesson_id,
        quiz_id=quiz.id,
        payload={
            "is_correct": bool(is_correct_answer),
            "attempt_number": attempt_number,
            "selected_option_ids": selected_option_ids,
        },
    )
    if is_correct_answer:
        track_engagement_event(
            db,
            user_id=student.id,
            event_type=EngagementEventType.QUIZ_PASSED,
            group_id=student.group_id,
            lesson_id=lesson_id,
            quiz_id=quiz.id,
        )
    if hint is not None:
        track_engagement_event(
            db,
            user_id=student.id,
            event_type=EngagementEventType.HINT_USED,
            group_id=student.group_id,
            lesson_id=lesson_id,
            quiz_id=quiz.id,
            payload={"attempt_number": attempt_number},
        )

    return LessonQuizSubmitResponse(
        quiz_id=quiz.id,
        correct=is_correct_answer,
        attempt_number=attempt_number,
        attempts_count=attempt_number,
        passed=quiz_passed,
        message="Верно!" if is_correct_answer else "Неверно, попробуйте ещё раз.",
        hint=hint,
        lesson_progress=lesson_progress,
    )


@router.get("/{lesson_id}/learn", response_model=LessonLearnResponse)
def get_lesson_learning_state(
    lesson_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonLearnResponse:
    lesson = _get_student_published_lesson_or_404(db, lesson_id, student.id)

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    quizzes = list(db.scalars(select(LessonQuiz).where(LessonQuiz.lesson_id == lesson_id)).all())
    total_quizzes = _count_total_quizzes(db, lesson_id)
    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )

    completed_tasks_count = _count_completed_tasks(db, lesson_id, student.id)
    if progress is not None:
        recalculate_lesson_progress(
            progress,
            total_steps=len(steps),
            completed_steps_count=progress.completed_steps_count,
            total_tasks=total_quizzes,
            completed_tasks_count=completed_tasks_count,
        )
        db.add(progress)
        context = get_course_and_module_for_lesson(db, lesson_id)
        if context is not None:
            course, _, _ = context
            recalculate_course_progress(db, student.id, course.id)
        db.commit()
        db.refresh(progress)

    return _build_learn_response(lesson, steps, quizzes, progress, total_quizzes, completed_tasks_count)


@router.post("/{lesson_id}/start", response_model=LessonProgressResponse)
def start_lesson(
    lesson_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonProgressResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    quizzes = list(db.scalars(select(LessonQuiz).where(LessonQuiz.lesson_id == lesson_id)).all())
    ordered_items = _ordered_lesson_items(steps, quizzes)
    total_steps = len(steps)
    total_items = len(ordered_items)
    if total_steps == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson has no steps")

    total_quizzes = _count_total_quizzes(db, lesson_id)
    completed_tasks_count = _count_completed_tasks(db, lesson_id, student.id)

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
            completed_quizzes_count=completed_tasks_count,
            progress_percent=0,
        )
    else:
        progress.current_step_index = max(0, min(progress.current_step_index, max(0, total_items - 1)))

    _serialize_progress(progress, total_steps, total_quizzes, completed_tasks_count)
    context = get_course_and_module_for_lesson(db, lesson_id)
    if context is not None:
        course, _, _ = context
        recalculate_course_progress(db, student.id, course.id)

    db.add(progress)
    db.commit()
    db.refresh(progress)
    return _serialize_progress(progress, total_steps, total_quizzes, completed_tasks_count)


@router.post("/{lesson_id}/next", response_model=LessonProgressResponse)
def go_to_next_step(
    lesson_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonProgressResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    quizzes = list(db.scalars(select(LessonQuiz).where(LessonQuiz.lesson_id == lesson_id)).all())
    ordered_items = _ordered_lesson_items(steps, quizzes)
    total_steps = len(steps)
    total_items = len(ordered_items)
    if total_steps == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson has no steps")

    total_quizzes = _count_total_quizzes(db, lesson_id)
    completed_tasks_count = _count_completed_tasks(db, lesson_id, student.id)

    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )
    if progress is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson is not started")

    progress.current_step_index = max(0, min(progress.current_step_index, max(0, total_items - 1)))
    was_completed = progress.status == LessonProgressStatus.COMPLETED
    current_item = ordered_items[progress.current_step_index] if total_items > 0 else None
    step_by_id = {step.id: step for step in steps}
    if current_item is not None and current_item[0] == "quiz":
        quiz_id = current_item[2]
        task = db.scalar(
            select(TaskProgress).where(
                TaskProgress.lesson_id == lesson_id,
                TaskProgress.student_id == student.id,
                TaskProgress.quiz_id == quiz_id,
            )
        )
        if task is None or task.status != TaskProgressStatus.COMPLETED:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Ответьте на квиз правильно, чтобы продолжить")
        progress.completed_quizzes_count = max(progress.completed_quizzes_count, completed_tasks_count)
    elif current_item is not None and current_item[0] == "step":
        step_id = current_item[2]
        current_step = step_by_id.get(step_id)
        if current_step is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Step not found")
        if current_step.block_type == StepBlockType.SCRATCH:
            if _is_scratch_step_passed(db, student.id, step_id):
                progress.completed_steps_count = min(total_steps, progress.completed_steps_count + 1)
                track_engagement_event(
                    db,
                    user_id=student.id,
                    event_type=EngagementEventType.STEP_COMPLETED,
                    group_id=student.group_id,
                    lesson_id=lesson_id,
                    step_id=step_id,
                    payload={"block_type": StepBlockType.SCRATCH.value},
                )
        else:
            progress.completed_steps_count = min(total_steps, progress.completed_steps_count + 1)
            apply_content_step_xp(db, student.id, step_id)
            track_engagement_event(
                db,
                user_id=student.id,
                event_type=EngagementEventType.STEP_COMPLETED,
                group_id=student.group_id,
                lesson_id=lesson_id,
                step_id=step_id,
                payload={"block_type": current_step.block_type.value},
            )

    if progress.current_step_index < total_items - 1:
        progress.current_step_index += 1
        progress.status = LessonProgressStatus.IN_PROGRESS

    _serialize_progress(progress, total_steps, total_quizzes, completed_tasks_count)
    became_completed = (not was_completed) and progress.status == LessonProgressStatus.COMPLETED
    if became_completed:
        process_user_achievement_event(
            db=db,
            user=student,
            event=AchievementEvent.LESSON_COMPLETED,
        )
        track_engagement_event(
            db,
            user_id=student.id,
            event_type=EngagementEventType.LESSON_COMPLETED,
            group_id=student.group_id,
            lesson_id=lesson_id,
        )
    context = get_course_and_module_for_lesson(db, lesson_id)
    if context is not None:
        course, _, _ = context
        recalculate_course_progress(db, student.id, course.id)

    db.add(progress)
    db.commit()
    db.refresh(progress)
    return _serialize_progress(progress, total_steps, total_quizzes, completed_tasks_count)


@router.post("/{lesson_id}/previous", response_model=LessonProgressResponse)
def go_to_previous_step(
    lesson_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonProgressResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    quizzes = list(db.scalars(select(LessonQuiz).where(LessonQuiz.lesson_id == lesson_id)).all())
    ordered_items = _ordered_lesson_items(steps, quizzes)
    total_steps = len(steps)
    total_items = len(ordered_items)
    if total_steps == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson has no steps")

    total_quizzes = _count_total_quizzes(db, lesson_id)
    completed_tasks_count = _count_completed_tasks(db, lesson_id, student.id)

    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )
    if progress is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson is not started")

    progress.current_step_index = max(0, min(progress.current_step_index, max(0, total_items - 1)))
    if progress.current_step_index > 0:
        progress.current_step_index -= 1

    _serialize_progress(progress, total_steps, total_quizzes, completed_tasks_count)
    context = get_course_and_module_for_lesson(db, lesson_id)
    if context is not None:
        course, _, _ = context
        recalculate_course_progress(db, student.id, course.id)

    db.add(progress)
    db.commit()
    db.refresh(progress)
    return _serialize_progress(progress, total_steps, total_quizzes, completed_tasks_count)


@router.post("/{lesson_id}/go-to", response_model=LessonProgressResponse)
def go_to_step(
    lesson_id: int,
    payload: LessonGoToStepRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> LessonProgressResponse:
    _get_student_published_lesson_or_404(db, lesson_id, student.id)

    steps = list(db.scalars(select(LessonStep).where(LessonStep.lesson_id == lesson_id)).all())
    quizzes = list(db.scalars(select(LessonQuiz).where(LessonQuiz.lesson_id == lesson_id)).all())
    ordered_items = _ordered_lesson_items(steps, quizzes)
    total_steps = len(steps)
    total_items = len(ordered_items)
    if total_steps == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson has no steps")

    if payload.step_index > total_items - 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Step index out of range")

    total_quizzes = _count_total_quizzes(db, lesson_id)
    completed_tasks_count = _count_completed_tasks(db, lesson_id, student.id)

    progress = db.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == student.id)
    )
    if progress is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson is not started")

    progress.current_step_index = payload.step_index
    _serialize_progress(progress, total_steps, total_quizzes, completed_tasks_count)

    context = get_course_and_module_for_lesson(db, lesson_id)
    if context is not None:
        course, _, _ = context
        recalculate_course_progress(db, student.id, course.id)

    db.add(progress)
    db.commit()
    db.refresh(progress)
    return _serialize_progress(progress, total_steps, total_quizzes, completed_tasks_count)
