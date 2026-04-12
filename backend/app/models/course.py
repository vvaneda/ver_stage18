from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, JSON, DateTime, Enum as SqlEnum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class ContentStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"


class StepBlockType(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    VIDEO = "video"
    SCRATCH = "scratch"


class ScratchTaskType(str, Enum):
    STRUCTURAL = "scratch_structural"
    CREATIVE = "scratch_creative"


class MediaSize(str, Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


class LessonProgressStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class TaskProgressStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class CourseProgressStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    banner_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    status: Mapped[ContentStatus] = mapped_column(
        SqlEnum(
            ContentStatus,
            name="content_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=ContentStatus.DRAFT,
    )
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    author: Mapped["User"] = relationship("User", back_populates="courses")
    modules: Mapped[list["CourseModule"]] = relationship(
        "CourseModule",
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="CourseModule.order",
    )
    progresses: Mapped[list["CourseProgress"]] = relationship(
        "CourseProgress",
        back_populates="course",
        cascade="all, delete-orphan",
    )


class CourseModule(Base):
    __tablename__ = "course_modules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    order: Mapped[int] = mapped_column("order_index", Integer, nullable=False, default=0)
    status: Mapped[ContentStatus] = mapped_column(
        SqlEnum(
            ContentStatus,
            name="content_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=ContentStatus.DRAFT,
    )

    course: Mapped[Course] = relationship("Course", back_populates="modules")
    lessons: Mapped[list["Lesson"]] = relationship(
        "Lesson",
        back_populates="module",
        cascade="all, delete-orphan",
        order_by="Lesson.order",
    )


class Lesson(Base):
    __tablename__ = "lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("course_modules.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    order: Mapped[int] = mapped_column("order_index", Integer, nullable=False, default=0)
    status: Mapped[ContentStatus] = mapped_column(
        SqlEnum(
            ContentStatus,
            name="content_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=ContentStatus.DRAFT,
    )

    module: Mapped[CourseModule] = relationship("CourseModule", back_populates="lessons")
    steps: Mapped[list["LessonStep"]] = relationship(
        "LessonStep",
        back_populates="lesson",
        cascade="all, delete-orphan",
        order_by="LessonStep.order",
    )
    progresses: Mapped[list["LessonProgress"]] = relationship(
        "LessonProgress",
        back_populates="lesson",
        cascade="all, delete-orphan",
    )
    quizzes: Mapped[list["LessonQuiz"]] = relationship(
        "LessonQuiz",
        back_populates="lesson",
        cascade="all, delete-orphan",
        order_by="LessonQuiz.order",
    )


class LessonStep(Base):
    __tablename__ = "lesson_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    block_type: Mapped[StepBlockType] = mapped_column(
        SqlEnum(
            StepBlockType,
            name="step_block_type",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=StepBlockType.TEXT,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    scratch_task_type: Mapped[ScratchTaskType | None] = mapped_column(
        SqlEnum(
            ScratchTaskType,
            name="scratch_task_type",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=True,
    )
    scratch_rules: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    media_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    media_size: Mapped[MediaSize] = mapped_column(
        SqlEnum(
            MediaSize,
            name="media_size",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=MediaSize.MEDIUM,
    )
    order: Mapped[int] = mapped_column("order_index", Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    lesson: Mapped[Lesson] = relationship("Lesson", back_populates="steps")


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (UniqueConstraint("lesson_id", "student_id", name="uq_lesson_progress_lesson_student"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[LessonProgressStatus] = mapped_column(
        SqlEnum(
            LessonProgressStatus,
            name="lesson_progress_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=LessonProgressStatus.IN_PROGRESS,
    )
    current_step_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_steps_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_quizzes_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    lesson: Mapped[Lesson] = relationship("Lesson", back_populates="progresses")
    student: Mapped["User"] = relationship("User", back_populates="lesson_progresses")


class LessonQuiz(Base):
    __tablename__ = "lesson_quizzes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    order: Mapped[int] = mapped_column("order_index", Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    lesson: Mapped[Lesson] = relationship("Lesson", back_populates="quizzes")
    options: Mapped[list["LessonQuizOption"]] = relationship(
        "LessonQuizOption",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="LessonQuizOption.order",
    )
    attempts: Mapped[list["LessonQuizAttempt"]] = relationship(
        "LessonQuizAttempt",
        back_populates="quiz",
        cascade="all, delete-orphan",
    )


class LessonQuizOption(Base):
    __tablename__ = "lesson_quiz_options"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    quiz_id: Mapped[int] = mapped_column(
        ForeignKey("lesson_quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    order: Mapped[int] = mapped_column("order_index", Integer, nullable=False, default=0)

    quiz: Mapped[LessonQuiz] = relationship("LessonQuiz", back_populates="options")


class LessonQuizAttempt(Base):
    __tablename__ = "lesson_quiz_attempts"
    __table_args__ = (
        UniqueConstraint("quiz_id", "student_id", "attempt_number", name="uq_quiz_student_attempt_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("lesson_quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    selected_option_id: Mapped[int] = mapped_column(
        ForeignKey("lesson_quiz_options.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    quiz: Mapped[LessonQuiz] = relationship("LessonQuiz", back_populates="attempts")


class TaskProgress(Base):
    __tablename__ = "task_progress"
    __table_args__ = (
        UniqueConstraint("lesson_id", "student_id", "quiz_id", name="uq_task_progress_lesson_student_quiz"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("lesson_quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[TaskProgressStatus] = mapped_column(
        SqlEnum(
            TaskProgressStatus,
            name="task_progress_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=TaskProgressStatus.IN_PROGRESS,
    )
    attempts_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class CourseProgress(Base):
    __tablename__ = "course_progress"
    __table_args__ = (
        UniqueConstraint("course_id", "student_id", name="uq_course_progress_course_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[CourseProgressStatus] = mapped_column(
        SqlEnum(
            CourseProgressStatus,
            name="course_progress_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=CourseProgressStatus.IN_PROGRESS,
    )
    completed_lessons_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_lessons_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    course: Mapped[Course] = relationship("Course", back_populates="progresses")
