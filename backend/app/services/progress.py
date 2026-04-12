from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.course import (
    ContentStatus,
    Course,
    CourseModule,
    CourseProgress,
    CourseProgressStatus,
    Lesson,
    LessonProgress,
    LessonProgressStatus,
    TaskProgress,
    TaskProgressStatus,
)


def calculate_percent(done: int, total: int) -> int:
    if total <= 0:
        return 0
    return int((done * 100) / total)


def get_course_and_module_for_lesson(db: Session, lesson_id: int) -> tuple[Course, CourseModule, Lesson] | None:
    row = db.execute(
        select(Course, CourseModule, Lesson)
        .join(CourseModule, CourseModule.course_id == Course.id)
        .join(Lesson, Lesson.module_id == CourseModule.id)
        .where(Lesson.id == lesson_id)
    ).first()
    if row is None:
        return None
    return row[0], row[1], row[2]


def get_published_lessons_for_course(db: Session, course_id: int) -> list[Lesson]:
    lessons = db.scalars(
        select(Lesson)
        .join(CourseModule, CourseModule.id == Lesson.module_id)
        .join(Course, Course.id == CourseModule.course_id)
        .where(
            Course.id == course_id,
            Course.status == ContentStatus.PUBLISHED,
            CourseModule.status == ContentStatus.PUBLISHED,
            Lesson.status == ContentStatus.PUBLISHED,
        )
        .order_by(CourseModule.order.asc(), Lesson.order.asc(), Lesson.id.asc())
    ).all()
    return list(lessons)


def is_lesson_unlocked_for_student(db: Session, lesson_id: int, student_id: int, course_id: int) -> bool:
    ordered_lessons = get_published_lessons_for_course(db, course_id)
    index = next((idx for idx, item in enumerate(ordered_lessons) if item.id == lesson_id), None)
    if index is None:
        return False
    if index == 0:
        return True

    previous_lesson_id = ordered_lessons[index - 1].id
    previous_progress = db.scalar(
        select(LessonProgress).where(
            LessonProgress.lesson_id == previous_lesson_id,
            LessonProgress.student_id == student_id,
        )
    )
    if previous_progress is None:
        return False

    return previous_progress.status == LessonProgressStatus.COMPLETED


def recalculate_lesson_progress(
    progress: LessonProgress,
    total_steps: int,
    completed_steps_count: int,
    total_tasks: int,
    completed_tasks_count: int,
) -> LessonProgress:
    progress.completed_steps_count = max(0, min(completed_steps_count, total_steps))
    progress.completed_quizzes_count = max(0, min(completed_tasks_count, total_tasks))

    step_percent = calculate_percent(progress.completed_steps_count, total_steps)
    task_percent = 100 if total_tasks == 0 else calculate_percent(progress.completed_quizzes_count, total_tasks)
    progress.progress_percent = int((step_percent + task_percent) / 2)

    steps_completed = total_steps > 0 and progress.completed_steps_count >= total_steps
    tasks_completed = total_tasks == 0 or progress.completed_quizzes_count >= total_tasks
    completed = steps_completed and tasks_completed

    progress.status = LessonProgressStatus.COMPLETED if completed else LessonProgressStatus.IN_PROGRESS
    progress.completed_at = datetime.now(UTC) if completed else None
    return progress


def upsert_task_progress(
    db: Session,
    student_id: int,
    lesson_id: int,
    quiz_id: int,
    is_correct: bool,
) -> TaskProgress:
    task_progress = db.scalar(
        select(TaskProgress).where(
            TaskProgress.student_id == student_id,
            TaskProgress.lesson_id == lesson_id,
            TaskProgress.quiz_id == quiz_id,
        )
    )

    if task_progress is None:
        task_progress = TaskProgress(
            student_id=student_id,
            lesson_id=lesson_id,
            quiz_id=quiz_id,
            status=TaskProgressStatus.IN_PROGRESS,
            attempts_count=0,
            progress_percent=0,
        )

    task_progress.attempts_count += 1

    if is_correct:
        task_progress.status = TaskProgressStatus.COMPLETED
        task_progress.progress_percent = 100
        task_progress.completed_at = task_progress.completed_at or datetime.now(UTC)
    else:
        if task_progress.status != TaskProgressStatus.COMPLETED:
            task_progress.status = TaskProgressStatus.IN_PROGRESS
            task_progress.progress_percent = 0

    db.add(task_progress)
    return task_progress


def recalculate_course_progress(db: Session, student_id: int, course_id: int) -> CourseProgress:
    published_lessons = get_published_lessons_for_course(db, course_id)
    lesson_ids = [lesson.id for lesson in published_lessons]
    total_lessons_count = len(lesson_ids)

    completed_lessons_count = 0
    if lesson_ids:
        lesson_progresses = db.scalars(
            select(LessonProgress).where(
                LessonProgress.student_id == student_id,
                LessonProgress.lesson_id.in_(lesson_ids),
                LessonProgress.status == LessonProgressStatus.COMPLETED,
            )
        ).all()
        completed_lessons_count = len(list(lesson_progresses))

    course_progress = db.scalar(
        select(CourseProgress).where(
            CourseProgress.student_id == student_id,
            CourseProgress.course_id == course_id,
        )
    )

    if course_progress is None:
        course_progress = CourseProgress(
            student_id=student_id,
            course_id=course_id,
        )

    course_progress.total_lessons_count = total_lessons_count
    course_progress.completed_lessons_count = completed_lessons_count
    course_progress.progress_percent = calculate_percent(completed_lessons_count, total_lessons_count)

    completed = total_lessons_count > 0 and completed_lessons_count >= total_lessons_count
    course_progress.status = CourseProgressStatus.COMPLETED if completed else CourseProgressStatus.IN_PROGRESS
    course_progress.completed_at = datetime.now(UTC) if completed else None

    db.add(course_progress)
    return course_progress
