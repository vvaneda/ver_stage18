from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import Enum
from zoneinfo import ZoneInfo

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.badge import Badge, UserBadge
from app.models.course import LessonProgress, LessonProgressStatus, TaskProgress, TaskProgressStatus
from app.models.scratch_submission import ScratchSubmission, ScratchSubmissionResult
from app.models.user import User
class AchievementEvent(str, Enum):
    LESSON_COMPLETED = "lesson_completed"
    QUIZ_SUCCESS = "quiz_success"
    SCRATCH_SUCCESS = "scratch_success"


@dataclass(frozen=True)
class BadgeDefinition:
    code: str
    title: str
    description: str
    icon: str


@dataclass(frozen=True)
class BadgeRule:
    badge_code: str
    min_value: int
    metric: str
    trigger_events: tuple[AchievementEvent, ...]


BADGE_DEFINITIONS: tuple[BadgeDefinition, ...] = (
    BadgeDefinition("discover_first_lesson", "Открытие: первый урок", "Ты впервые завершил урок.", "📘"),
    BadgeDefinition("discover_first_quiz", "Открытие: первый квиз", "Ты впервые решил квиз правильно.", "🧠"),
    BadgeDefinition("discover_first_scratch", "Открытие: первый Scratch", "Ты впервые успешно выполнил Scratch-задание.", "🎮"),
    BadgeDefinition("discover_first_level_up", "Открытие: новый уровень", "Ты впервые поднялся до 2 уровня.", "⭐"),
    BadgeDefinition("discover_first_streak", "Открытие: серия дней", "Ты впервые собрал серию 3 дня подряд.", "🔥"),
)

BADGE_RULES: tuple[BadgeRule, ...] = (
    BadgeRule("discover_first_lesson", 1, "completed_lessons", (AchievementEvent.LESSON_COMPLETED,)),
    BadgeRule("discover_first_quiz", 1, "passed_quizzes", (AchievementEvent.QUIZ_SUCCESS,)),
    BadgeRule("discover_first_scratch", 1, "passed_scratch", (AchievementEvent.SCRATCH_SUCCESS,)),
    BadgeRule("discover_first_level_up", 2, "level", (AchievementEvent.LESSON_COMPLETED, AchievementEvent.QUIZ_SUCCESS, AchievementEvent.SCRATCH_SUCCESS)),
    BadgeRule("discover_first_streak", 3, "current_streak", (AchievementEvent.LESSON_COMPLETED, AchievementEvent.QUIZ_SUCCESS, AchievementEvent.SCRATCH_SUCCESS)),
)


def _now_in_timezone(timezone_name: str) -> datetime:
    return datetime.now(ZoneInfo(timezone_name))


def _activity_day(occurred_at: datetime | None, timezone_name: str) -> date:
    if occurred_at is None:
        return _now_in_timezone(timezone_name).date()
    if occurred_at.tzinfo is None:
        occurred_at = occurred_at.replace(tzinfo=UTC)
    return occurred_at.astimezone(ZoneInfo(timezone_name)).date()


def update_streak_for_activity(user: User, activity_date: date) -> bool:
    last_date = user.last_activity_date
    if last_date is not None and activity_date < last_date:
        return False

    if last_date is None:
        user.current_streak = 1
    elif activity_date == last_date:
        return False
    elif activity_date == last_date + timedelta(days=1):
        user.current_streak = int(user.current_streak or 0) + 1
    else:
        user.current_streak = 1

    user.longest_streak = max(int(user.longest_streak or 0), int(user.current_streak or 0))
    user.last_activity_date = activity_date
    return True


def _ensure_badges(db: Session) -> dict[str, Badge]:
    codes = [item.code for item in BADGE_DEFINITIONS]
    existing = {
        item.code: item
        for item in db.scalars(select(Badge).where(Badge.code.in_(codes))).all()
    }

    for definition in BADGE_DEFINITIONS:
        if definition.code in existing:
            continue
        badge = Badge(
            code=definition.code,
            title=definition.title,
            description=definition.description,
            icon=definition.icon,
        )
        db.add(badge)
        existing[definition.code] = badge

    db.flush()
    return existing


def _metric_values(db: Session, user: User) -> dict[str, int]:
    completed_lessons = int(
        db.scalar(
            select(func.count(LessonProgress.id)).where(
                LessonProgress.student_id == user.id,
                LessonProgress.status == LessonProgressStatus.COMPLETED,
            )
        )
        or 0
    )
    passed_quizzes = int(
        db.scalar(
            select(func.count(TaskProgress.id)).where(
                TaskProgress.student_id == user.id,
                TaskProgress.status == TaskProgressStatus.COMPLETED,
            )
        )
        or 0
    )
    passed_scratch = int(
        db.scalar(
            select(func.count(distinct(ScratchSubmission.task_id))).where(
                ScratchSubmission.user_id == user.id,
                ScratchSubmission.result == ScratchSubmissionResult.PASS,
            )
        )
        or 0
    )
    level = max(1, int(user.level or 1))

    return {
        "completed_lessons": completed_lessons,
        "passed_quizzes": passed_quizzes,
        "passed_scratch": passed_scratch,
        "level": int(level),
        "current_streak": int(user.current_streak or 0),
    }


def _award_badge_if_new(db: Session, user_id: int, badge_id: int) -> UserBadge | None:
    existing = db.scalar(
        select(UserBadge).where(
            UserBadge.user_id == user_id,
            UserBadge.badge_id == badge_id,
        )
    )
    if existing is not None:
        return None

    item = UserBadge(user_id=user_id, badge_id=badge_id, is_seen=False)
    db.add(item)
    db.flush()
    return item


def process_user_achievement_event(
    db: Session,
    user: User,
    event: AchievementEvent,
    timezone_name: str | None = None,
    occurred_at: datetime | None = None,
) -> list[UserBadge]:
    active_timezone = timezone_name or get_settings().app_timezone
    activity_date = _activity_day(occurred_at, active_timezone)
    update_streak_for_activity(user, activity_date)
    db.add(user)

    badge_by_code = _ensure_badges(db)
    metrics = _metric_values(db, user)

    awarded: list[UserBadge] = []
    for rule in BADGE_RULES:
        if event not in rule.trigger_events:
            continue
        current_value = int(metrics.get(rule.metric, 0))
        if current_value < rule.min_value:
            continue
        badge = badge_by_code.get(rule.badge_code)
        if badge is None:
            continue
        granted = _award_badge_if_new(db, user.id, badge.id)
        if granted is not None:
            awarded.append(granted)

    return awarded


def list_user_badges(db: Session, user_id: int) -> list[UserBadge]:
    active_codes = [item.code for item in BADGE_DEFINITIONS]
    return list(
        db.scalars(
            select(UserBadge)
            .join(Badge, Badge.id == UserBadge.badge_id)
            .options(selectinload(UserBadge.badge))
            .where(
                UserBadge.user_id == user_id,
                Badge.code.in_(active_codes),
            )
            .order_by(UserBadge.awarded_at.desc(), UserBadge.id.desc())
        ).all()
    )


def pop_new_user_badges(db: Session, user_id: int) -> list[UserBadge]:
    active_codes = [item.code for item in BADGE_DEFINITIONS]
    items = list(
        db.scalars(
            select(UserBadge)
            .join(Badge, Badge.id == UserBadge.badge_id)
            .options(selectinload(UserBadge.badge))
            .where(
                UserBadge.user_id == user_id,
                UserBadge.is_seen.is_(False),
                Badge.code.in_(active_codes),
            )
            .order_by(UserBadge.awarded_at.asc(), UserBadge.id.asc())
        ).all()
    )

    for item in items:
        item.is_seen = True
        db.add(item)

    return items
