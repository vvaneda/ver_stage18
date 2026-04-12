import os
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.course import ContentStatus, Course, CourseModule, Lesson, LessonProgress, LessonProgressStatus, LessonQuiz, LessonStep
from app.models.group import Group
from app.models.user import User, UserRole
from app.services.progress import is_lesson_unlocked_for_student, recalculate_course_progress
from app.schemas.course import (
    CourseCreateRequest,
    CourseResponse,
    CourseStructureResponse,
    CourseUpdateRequest,
    LessonCreateRequest,
    LessonResponse,
    LessonUpdateRequest,
    ModuleCreateRequest,
    ModuleResponse,
    ModuleUpdateRequest,
)

router = APIRouter(prefix="/courses", tags=["courses"])
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", "./uploads")).resolve()
UPLOAD_DIR = MEDIA_ROOT / "course-banners"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _is_visible_to_student(item_status: ContentStatus) -> bool:
    return item_status == ContentStatus.PUBLISHED


def _serialize_course(course: Course, user: User, db: Session) -> CourseStructureResponse:
    if user.role == UserRole.STUDENT:
        modules = [module for module in course.modules if _is_visible_to_student(module.status)]
    else:
        modules = list(course.modules)

    lesson_ids: list[int] = []
    for module in modules:
        source_lessons = [lesson for lesson in module.lessons if user.role != UserRole.STUDENT or _is_visible_to_student(lesson.status)]
        lesson_ids.extend([lesson.id for lesson in source_lessons])

    steps_count_map: dict[int, int] = {}
    quizzes_count_map: dict[int, int] = {}
    total_items_map: dict[int, int] = {}
    progress_map: dict[int, LessonProgress] = {}
    if lesson_ids and user.role == UserRole.STUDENT:
        steps_rows = db.execute(
            select(LessonStep.lesson_id, func.count(LessonStep.id))
            .where(LessonStep.lesson_id.in_(lesson_ids))
            .group_by(LessonStep.lesson_id)
        ).all()
        steps_count_map = {lesson_id: int(count) for lesson_id, count in steps_rows}
        quiz_rows = db.execute(
            select(LessonQuiz.lesson_id, func.count(LessonQuiz.id))
            .where(LessonQuiz.lesson_id.in_(lesson_ids))
            .group_by(LessonQuiz.lesson_id)
        ).all()
        quizzes_count_map = {lesson_id: int(count) for lesson_id, count in quiz_rows}
        total_items_map = {
            lesson_id: steps_count_map.get(lesson_id, 0) + quizzes_count_map.get(lesson_id, 0)
            for lesson_id in lesson_ids
        }

        progresses = db.scalars(
            select(LessonProgress).where(
                LessonProgress.student_id == user.id,
                LessonProgress.lesson_id.in_(lesson_ids),
            )
        ).all()
        progress_map = {progress.lesson_id: progress for progress in progresses}

    module_responses: list[ModuleResponse] = []
    for module in sorted(modules, key=lambda item: item.order):
        if user.role == UserRole.STUDENT:
            lessons = [lesson for lesson in module.lessons if _is_visible_to_student(lesson.status)]
        else:
            lessons = list(module.lessons)

        module_responses.append(
            ModuleResponse(
                id=module.id,
                title=module.title,
                description=module.description,
                order=module.order,
                status=module.status,
                lessons=[
                    LessonResponse(
                        id=lesson.id,
                        title=lesson.title,
                        description=lesson.description,
                        order=lesson.order,
                        status=lesson.status,
                        completed_steps_count=(
                            min(
                                progress_map[lesson.id].completed_steps_count + progress_map[lesson.id].completed_quizzes_count,
                                total_items_map.get(lesson.id, 0),
                            )
                            if user.role == UserRole.STUDENT and lesson.id in progress_map
                            else 0 if user.role == UserRole.STUDENT
                            else None
                        ),
                        total_steps=total_items_map.get(lesson.id, 0) if user.role == UserRole.STUDENT else None,
                        is_completed=(
                            lesson.id in progress_map
                            and total_items_map.get(lesson.id, 0) > 0
                            and min(
                                progress_map[lesson.id].completed_steps_count + progress_map[lesson.id].completed_quizzes_count,
                                total_items_map.get(lesson.id, 0),
                            )
                            >= total_items_map.get(lesson.id, 0)
                            if user.role == UserRole.STUDENT
                            else None
                        ),
                        is_unlocked=(
                            is_lesson_unlocked_for_student(db, lesson.id, user.id, course.id)
                            if user.role == UserRole.STUDENT
                            else None
                        ),
                        progress_percent=(
                            progress_map[lesson.id].progress_percent
                            if user.role == UserRole.STUDENT and lesson.id in progress_map
                            else 0 if user.role == UserRole.STUDENT
                            else None
                        ),
                    )
                    for lesson in sorted(lessons, key=lambda item: item.order)
                ],
            )
        )

    course_progress_percent = None
    completed_lessons_count = None
    total_lessons_count = None
    if user.role == UserRole.STUDENT:
        course_progress = recalculate_course_progress(db, user.id, course.id)
        db.commit()
        db.refresh(course_progress)
        course_progress_percent = course_progress.progress_percent
        completed_lessons_count = course_progress.completed_lessons_count
        total_lessons_count = course_progress.total_lessons_count

    return CourseStructureResponse(
        id=course.id,
        title=course.title,
        description=course.description,
        banner_url=course.banner_url,
        status=course.status,
        author_id=course.author_id,
        progress_percent=course_progress_percent,
        completed_lessons_count=completed_lessons_count,
        total_lessons_count=total_lessons_count,
        modules=module_responses,
    )


def _get_teacher_course_or_404(db: Session, teacher: User, course_id: int) -> Course:
    course = db.scalar(
        select(Course)
        .options(selectinload(Course.modules).selectinload(CourseModule.lessons))
        .where(Course.id == course_id, Course.author_id == teacher.id)
    )
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    return course


@router.post("", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> CourseResponse:
    course = Course(
        title=payload.title.strip(),
        description=payload.description,
        banner_url=payload.banner_url,
        status=payload.status,
        author_id=teacher.id,
    )
    db.add(course)
    db.commit()
    db.refresh(course)

    return CourseResponse.model_validate(course)


@router.get("", response_model=list[CourseResponse])
def list_courses(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[CourseResponse]:
    query = select(Course)

    if current_user.role == UserRole.STUDENT:
        if current_user.group_id is None:
            return []
        group = db.scalar(select(Group).where(Group.id == current_user.group_id))
        if group is None or group.assigned_course_id is None:
            return []
        query = query.where(
            Course.id == group.assigned_course_id,
            Course.status == ContentStatus.PUBLISHED,
        )
    elif current_user.role == UserRole.TEACHER:
        query = query.where(Course.author_id == current_user.id)

    courses = db.scalars(query.order_by(Course.id.desc())).all()
    return [CourseResponse.model_validate(course) for course in courses]


@router.get("/{course_id}", response_model=CourseStructureResponse)
def get_course_structure(
    course_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseStructureResponse:
    course = db.scalar(
        select(Course)
        .options(selectinload(Course.modules).selectinload(CourseModule.lessons))
        .where(Course.id == course_id)
    )
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    if current_user.role == UserRole.TEACHER and course.author_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    if current_user.role == UserRole.STUDENT:
        if not _is_visible_to_student(course.status):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
        if current_user.group_id is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
        group = db.scalar(select(Group).where(Group.id == current_user.group_id))
        if group is None or group.assigned_course_id != course.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    return _serialize_course(course, current_user, db)


@router.patch("/{course_id}", response_model=CourseResponse)
def update_course(
    course_id: int,
    payload: CourseUpdateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> CourseResponse:
    course = _get_teacher_course_or_404(db, teacher, course_id)

    if payload.title is not None:
        course.title = payload.title.strip()
    if payload.description is not None:
        course.description = payload.description
    if payload.banner_url is not None:
        course.banner_url = payload.banner_url
    if payload.status is not None:
        course.status = payload.status

    db.add(course)
    db.commit()
    db.refresh(course)

    return CourseResponse.model_validate(course)


@router.patch("/{course_id}/banner", response_model=CourseResponse)
async def update_course_banner(
    course_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
    banner_url: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
) -> CourseResponse:
    course = _get_teacher_course_or_404(db, teacher, course_id)

    if file is not None:
        extension = Path(file.filename or "").suffix.lower() or ".bin"
        filename = f"{uuid4().hex}{extension}"
        destination = UPLOAD_DIR / filename
        content = await file.read()
        destination.write_bytes(content)
        course.banner_url = f"/media/course-banners/{filename}"
    elif banner_url is not None:
        trimmed = banner_url.strip()
        course.banner_url = trimmed if trimmed else None
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide banner_url or file")

    db.add(course)
    db.commit()
    db.refresh(course)
    return CourseResponse.model_validate(course)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(
    course_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> Response:
    course = _get_teacher_course_or_404(db, teacher, course_id)
    db.delete(course)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{course_id}/modules", response_model=ModuleResponse, status_code=status.HTTP_201_CREATED)
def create_module(
    course_id: int,
    payload: ModuleCreateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> ModuleResponse:
    _get_teacher_course_or_404(db, teacher, course_id)

    module = CourseModule(
        course_id=course_id,
        title=payload.title.strip(),
        description=payload.description,
        order=payload.order,
        status=payload.status,
    )
    db.add(module)
    db.commit()
    db.refresh(module)

    return ModuleResponse(
        id=module.id,
        title=module.title,
        description=module.description,
        order=module.order,
        status=module.status,
        lessons=[],
    )


@router.patch("/{course_id}/modules/{module_id}", response_model=ModuleResponse)
def update_module(
    course_id: int,
    module_id: int,
    payload: ModuleUpdateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> ModuleResponse:
    _get_teacher_course_or_404(db, teacher, course_id)

    module = db.scalar(
        select(CourseModule)
        .options(selectinload(CourseModule.lessons))
        .where(CourseModule.id == module_id, CourseModule.course_id == course_id)
    )
    if module is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Module not found")

    if payload.title is not None:
        module.title = payload.title.strip()
    if payload.description is not None:
        module.description = payload.description
    if payload.order is not None:
        module.order = payload.order
    if payload.status is not None:
        module.status = payload.status

    db.add(module)
    db.commit()
    db.refresh(module)

    return ModuleResponse(
        id=module.id,
        title=module.title,
        description=module.description,
        order=module.order,
        status=module.status,
        lessons=[
            LessonResponse(
                id=lesson.id,
                title=lesson.title,
                description=lesson.description,
                order=lesson.order,
                status=lesson.status,
            )
            for lesson in sorted(module.lessons, key=lambda item: item.order)
        ],
    )


@router.delete("/{course_id}/modules/{module_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_module(
    course_id: int,
    module_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> Response:
    _get_teacher_course_or_404(db, teacher, course_id)

    module = db.scalar(select(CourseModule).where(CourseModule.id == module_id, CourseModule.course_id == course_id))
    if module is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Module not found")

    db.delete(module)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{course_id}/modules/{module_id}/lessons",
    response_model=LessonResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_lesson(
    course_id: int,
    module_id: int,
    payload: LessonCreateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> LessonResponse:
    _get_teacher_course_or_404(db, teacher, course_id)

    module = db.scalar(select(CourseModule).where(CourseModule.id == module_id, CourseModule.course_id == course_id))
    if module is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Module not found")

    lesson = Lesson(
        module_id=module_id,
        title=payload.title.strip(),
        description=payload.description,
        order=payload.order,
        status=payload.status,
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    return LessonResponse.model_validate(lesson)


@router.patch("/{course_id}/modules/{module_id}/lessons/{lesson_id}", response_model=LessonResponse)
def update_lesson(
    course_id: int,
    module_id: int,
    lesson_id: int,
    payload: LessonUpdateRequest,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> LessonResponse:
    _get_teacher_course_or_404(db, teacher, course_id)

    module = db.scalar(select(CourseModule).where(CourseModule.id == module_id, CourseModule.course_id == course_id))
    if module is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Module not found")

    lesson = db.scalar(select(Lesson).where(Lesson.id == lesson_id, Lesson.module_id == module_id))
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    if payload.title is not None:
        lesson.title = payload.title.strip()
    if payload.description is not None:
        lesson.description = payload.description
    if payload.order is not None:
        lesson.order = payload.order
    if payload.status is not None:
        lesson.status = payload.status

    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    return LessonResponse.model_validate(lesson)


@router.delete("/{course_id}/modules/{module_id}/lessons/{lesson_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lesson(
    course_id: int,
    module_id: int,
    lesson_id: int,
    teacher: User = Depends(require_roles(UserRole.TEACHER)),
    db: Session = Depends(get_db),
) -> Response:
    _get_teacher_course_or_404(db, teacher, course_id)

    module = db.scalar(select(CourseModule).where(CourseModule.id == module_id, CourseModule.course_id == course_id))
    if module is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Module not found")

    lesson = db.scalar(select(Lesson).where(Lesson.id == lesson_id, Lesson.module_id == module_id))
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    db.delete(lesson)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
