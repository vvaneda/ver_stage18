from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.course import ContentStatus, Course, CourseModule, Lesson
from app.models.user import User, UserRole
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


def _is_visible_to_student(item_status: ContentStatus) -> bool:
    return item_status == ContentStatus.PUBLISHED


def _serialize_course(course: Course, user: User) -> CourseStructureResponse:
    if user.role == UserRole.STUDENT:
        modules = [module for module in course.modules if _is_visible_to_student(module.status)]
    else:
        modules = list(course.modules)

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
                    )
                    for lesson in sorted(lessons, key=lambda item: item.order)
                ],
            )
        )

    return CourseStructureResponse(
        id=course.id,
        title=course.title,
        description=course.description,
        status=course.status,
        author_id=course.author_id,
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
        query = query.where(Course.status == ContentStatus.PUBLISHED)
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

    if current_user.role == UserRole.STUDENT and not _is_visible_to_student(course.status):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    return _serialize_course(course, current_user)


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
    if payload.status is not None:
        course.status = payload.status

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
