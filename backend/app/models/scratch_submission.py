from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import JSON, DateTime, Enum as SqlEnum, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ScratchSubmissionStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    CHECKED = "checked"


class ScratchSubmissionResult(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    NEEDS_REVIEW = "needs_review"


class ScratchSubmission(Base):
    __tablename__ = "scratch_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("lesson_steps.id", ondelete="CASCADE"), nullable=False, index=True)
    project_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[ScratchSubmissionStatus] = mapped_column(
        SqlEnum(
            ScratchSubmissionStatus,
            name="scratch_submission_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
    )
    result: Mapped[ScratchSubmissionResult | None] = mapped_column(
        SqlEnum(
            ScratchSubmissionResult,
            name="scratch_submission_result",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=True,
    )
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
