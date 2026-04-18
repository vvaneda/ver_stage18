from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any

from sqlalchemy.orm import Session

from app.models.engagement import EngagementEvent


class EngagementEventType(str, Enum):
    LOGIN = "login"
    STEP_COMPLETED = "step_completed"
    LESSON_COMPLETED = "lesson_completed"
    QUIZ_ATTEMPT = "quiz_attempt"
    QUIZ_PASSED = "quiz_passed"
    HINT_USED = "hint_used"
    SCRATCH_DRAFT = "scratch_draft"
    SCRATCH_SUBMITTED = "scratch_submitted"
    SCRATCH_CHECK_PASS = "scratch_check_pass"
    SCRATCH_CHECK_FAIL = "scratch_check_fail"
    SCRATCH_REVIEW_PASS = "scratch_review_pass"
    SCRATCH_REVIEW_FAIL = "scratch_review_fail"
    REWARD_EARNED = "reward_earned"
    OPTIONAL_ACTIVITY = "optional_activity"


def track_engagement_event(
    db: Session,
    *,
    user_id: int,
    event_type: EngagementEventType,
    group_id: int | None = None,
    course_id: int | None = None,
    lesson_id: int | None = None,
    step_id: int | None = None,
    quiz_id: int | None = None,
    submission_id: int | None = None,
    occurred_at: datetime | None = None,
    payload: dict[str, Any] | None = None,
) -> EngagementEvent:
    from app.services.leaderboard import recalculate_group_leaderboard

    event = EngagementEvent(
        user_id=user_id,
        event_type=event_type.value,
        group_id=group_id,
        course_id=course_id,
        lesson_id=lesson_id,
        step_id=step_id,
        quiz_id=quiz_id,
        submission_id=submission_id,
        occurred_at=occurred_at or datetime.now(UTC),
        payload=payload or {},
    )
    db.add(event)
    if group_id is not None:
        recalculate_group_leaderboard(db, group_id)
    return event
