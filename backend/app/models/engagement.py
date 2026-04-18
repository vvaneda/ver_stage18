from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class EngagementEvent(Base):
    __tablename__ = "engagement_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)

    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id", ondelete="SET NULL"), nullable=True, index=True)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), nullable=True, index=True)
    lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True, index=True)
    step_id: Mapped[int | None] = mapped_column(ForeignKey("lesson_steps.id", ondelete="SET NULL"), nullable=True, index=True)
    quiz_id: Mapped[int | None] = mapped_column(ForeignKey("lesson_quizzes.id", ondelete="SET NULL"), nullable=True, index=True)
    submission_id: Mapped[int | None] = mapped_column(
        ForeignKey("scratch_submissions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    user: Mapped["User"] = relationship("User", back_populates="engagement_events")


class EngagementSnapshot(Base):
    __tablename__ = "engagement_snapshots"
    __table_args__ = (
        UniqueConstraint("user_id", "window_start", "window_end", name="uq_engagement_snapshot_user_window"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id", ondelete="SET NULL"), nullable=True, index=True)

    window_start: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    window_end: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)

    b_value: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    c_value: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    e_value: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    m_lin: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    m_f: Mapped[float] = mapped_column(Numeric(8, 3), nullable=False)

    b1: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    b2: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    b3: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    c1: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    c2: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    c3: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    e1: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    e2: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)
    e3: Mapped[float] = mapped_column(Numeric(8, 6), nullable=False)

    engagement_category: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    risk_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    user: Mapped["User"] = relationship("User", back_populates="engagement_snapshots")
