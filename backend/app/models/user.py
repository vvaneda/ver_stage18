from enum import Enum
from typing import TYPE_CHECKING

from datetime import date

from sqlalchemy import Date, DateTime, Enum as SqlEnum, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.badge import UserBadge
    from app.models.course import Course, CourseProgress, LessonProgress, TaskProgress
    from app.models.engagement import EngagementEvent, EngagementSnapshot
    from app.models.group import Group
    from app.models.leaderboard import LeaderboardEntry
    from app.models.shop import UserItem, XpTransaction


class UserRole(str, Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SqlEnum(
            UserRole,
            name="user_role",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=UserRole.STUDENT,
    )

    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    student_grade: Mapped[int | None] = mapped_column(Integer, nullable=True)
    teacher_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    admin_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    level: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    current_xp: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    xp_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    current_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    longest_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_activity_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("groups.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    teacher_groups: Mapped[list["Group"]] = relationship(
        "Group",
        back_populates="teacher",
        foreign_keys="Group.teacher_id",
    )
    courses: Mapped[list["Course"]] = relationship(
        "Course",
        back_populates="author",
        foreign_keys="Course.author_id",
    )
    lesson_progresses: Mapped[list["LessonProgress"]] = relationship(
        "LessonProgress",
        back_populates="student",
        foreign_keys="LessonProgress.student_id",
    )
    task_progresses: Mapped[list["TaskProgress"]] = relationship(
        "TaskProgress",
        foreign_keys="TaskProgress.student_id",
    )
    course_progresses: Mapped[list["CourseProgress"]] = relationship(
        "CourseProgress",
        foreign_keys="CourseProgress.student_id",
    )
    badges: Mapped[list["UserBadge"]] = relationship(
        "UserBadge",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    student_group: Mapped["Group | None"] = relationship(
        "Group",
        back_populates="students",
        foreign_keys=[group_id],
    )
    items: Mapped[list["UserItem"]] = relationship(
        "UserItem",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    xp_transactions: Mapped[list["XpTransaction"]] = relationship(
        "XpTransaction",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    engagement_events: Mapped[list["EngagementEvent"]] = relationship(
        "EngagementEvent",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    engagement_snapshots: Mapped[list["EngagementSnapshot"]] = relationship(
        "EngagementSnapshot",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    leaderboard_entries: Mapped[list["LeaderboardEntry"]] = relationship(
        "LeaderboardEntry",
        back_populates="user",
        cascade="all, delete-orphan",
    )
