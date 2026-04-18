from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.engagement import EngagementEvent
from app.models.group import Group
from app.models.leaderboard import Leaderboard, LeaderboardEntry
from app.models.user import User, UserRole
from app.services.gamification import calculate_course_unit_progress

# Явная и детерминированная формула рейтинга (сумма весов = 1.0):
# score = 0.45 * XP_norm + 0.35 * progress_norm + 0.20 * activity_norm
XP_WEIGHT = 0.45
PROGRESS_WEIGHT = 0.35
ACTIVITY_WEIGHT = 0.20
ACTIVITY_WINDOW_DAYS = 14
TOP_LIMIT_DEFAULT = 5
TOP_LIMIT_MAX = 10

AVATAR_SET = ["🦊", "🐼", "🦁", "🐯", "🐬", "🦉", "🐻", "🐸", "🐨", "🐰", "🐧", "🦄"]


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def safe_nickname(user_id: int) -> str:
    return f"Ученик #{user_id}"


def profile_nickname(full_name: str | None, user_id: int) -> str:
    value = (full_name or "").strip()
    return value if value else safe_nickname(user_id)


def safe_avatar(user_id: int) -> str:
    if user_id <= 0:
        return AVATAR_SET[0]
    return AVATAR_SET[(user_id - 1) % len(AVATAR_SET)]


@dataclass(frozen=True)
class LeaderboardRow:
    user_id: int
    nickname: str
    avatar: str
    score: float
    xp_norm: float
    progress_norm: float
    activity_norm: float


def group_students(db: Session, group_id: int) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .where(User.group_id == group_id, User.role == UserRole.STUDENT)
            .order_by(User.id.asc())
        ).all()
    )


def ensure_group_for_teacher(db: Session, teacher_id: int, group_id: int) -> Group | None:
    return db.scalar(select(Group).where(Group.id == group_id, Group.teacher_id == teacher_id))


def ensure_group_for_admin(db: Session, group_id: int) -> Group | None:
    return db.get(Group, group_id)


def _progress_norm_for_students(db: Session, group: Group, students: list[User]) -> dict[int, float]:
    if group.assigned_course_id is None:
        return {student.id: 0.0 for student in students}
    result: dict[int, float] = {}
    for student in students:
        _, _, progress_percent = calculate_course_unit_progress(
            db=db,
            user_id=student.id,
            course_id=group.assigned_course_id,
        )
        result[student.id] = clamp01(progress_percent / 100.0)
    return result


def _activity_norm_for_students(db: Session, students: list[User], *, now: datetime | None = None) -> dict[int, float]:
    if not students:
        return {}
    safe_now = now or datetime.now(UTC)
    lower = safe_now - timedelta(days=ACTIVITY_WINDOW_DAYS)
    user_ids = [student.id for student in students]
    events = list(
        db.scalars(
            select(EngagementEvent)
            .where(
                EngagementEvent.user_id.in_(user_ids),
                EngagementEvent.occurred_at >= lower,
            )
            .order_by(EngagementEvent.occurred_at.asc(), EngagementEvent.id.asc())
        ).all()
    )
    active_days_map: dict[int, set[datetime.date]] = {user_id: set() for user_id in user_ids}
    for event in events:
        event_dt = event.occurred_at
        if event_dt.tzinfo is None:
            event_dt = event_dt.replace(tzinfo=UTC)
        else:
            event_dt = event_dt.astimezone(UTC)
        active_days_map[event.user_id].add(event_dt.date())

    for student in students:
        if student.last_activity_date is None:
            continue
        if student.last_activity_date >= lower.date():
            active_days_map[student.id].add(student.last_activity_date)

    return {
        user_id: clamp01(len(active_days) / ACTIVITY_WINDOW_DAYS)
        for user_id, active_days in active_days_map.items()
    }


def _xp_norm_for_students(students: list[User]) -> dict[int, float]:
    if not students:
        return {}
    max_xp = max(max(0, int(student.xp_total or 0)) for student in students)
    if max_xp <= 0:
        return {student.id: 0.0 for student in students}
    return {
        student.id: clamp01(max(0, int(student.xp_total or 0)) / max_xp)
        for student in students
    }


def _calculate_rows(db: Session, group: Group, students: list[User]) -> list[LeaderboardRow]:
    xp_norm_map = _xp_norm_for_students(students)
    progress_norm_map = _progress_norm_for_students(db, group, students)
    activity_norm_map = _activity_norm_for_students(db, students)

    rows: list[LeaderboardRow] = []
    for student in students:
        xp_norm = xp_norm_map.get(student.id, 0.0)
        progress_norm = progress_norm_map.get(student.id, 0.0)
        activity_norm = activity_norm_map.get(student.id, 0.0)
        score = clamp01(
            (XP_WEIGHT * xp_norm)
            + (PROGRESS_WEIGHT * progress_norm)
            + (ACTIVITY_WEIGHT * activity_norm)
        )
        rows.append(
            LeaderboardRow(
                user_id=student.id,
                nickname=profile_nickname(student.full_name, student.id),
                avatar=safe_avatar(student.id),
                score=score,
                xp_norm=xp_norm,
                progress_norm=progress_norm,
                activity_norm=activity_norm,
            )
        )
    rows.sort(key=lambda item: (-item.score, item.user_id))
    return rows


def recalculate_group_leaderboard(db: Session, group_id: int, *, now: datetime | None = None) -> Leaderboard | None:
    group = db.get(Group, group_id)
    if group is None:
        return None
    students = group_students(db, group_id)
    safe_now = now or datetime.now(UTC)
    leaderboard = db.scalar(select(Leaderboard).where(Leaderboard.group_id == group_id))
    if leaderboard is None:
        leaderboard = Leaderboard(group_id=group_id, last_calculated_at=safe_now)
        db.add(leaderboard)
        db.flush()

    rows = _calculate_rows(db, group, students)
    existing_entries = {
        entry.user_id: entry
        for entry in db.scalars(
            select(LeaderboardEntry).where(LeaderboardEntry.leaderboard_id == leaderboard.id)
        ).all()
    }

    active_user_ids = {student.id for student in students}
    if active_user_ids:
        stale_ids = [
            entry.id
            for entry in existing_entries.values()
            if entry.user_id not in active_user_ids
        ]
    else:
        stale_ids = [entry.id for entry in existing_entries.values()]
    if stale_ids:
        db.execute(delete(LeaderboardEntry).where(LeaderboardEntry.id.in_(stale_ids)))

    for index, row in enumerate(rows, start=1):
        entry = existing_entries.get(row.user_id)
        if entry is None:
            entry = LeaderboardEntry(
                leaderboard_id=leaderboard.id,
                user_id=row.user_id,
                score=row.score,
                rank=index,
                snapshot={},
            )
        entry.score = row.score
        entry.rank = index  # последовательный ранг: 1, 2, 3, 4 ...
        entry.snapshot = {
            "nickname": row.nickname,
            "avatar": row.avatar,
            "xp_norm": row.xp_norm,
            "progress_norm": row.progress_norm,
            "activity_norm": row.activity_norm,
            "weights": {
                "xp": XP_WEIGHT,
                "progress": PROGRESS_WEIGHT,
                "activity": ACTIVITY_WEIGHT,
            },
        }
        db.add(entry)

    leaderboard.last_calculated_at = safe_now
    db.add(leaderboard)
    db.flush()
    return leaderboard


def entry_to_public_payload(entry: LeaderboardEntry) -> dict[str, float | int | str]:
    snapshot = entry.snapshot or {}
    return {
        "user_id": entry.user_id,
        "nickname": str(snapshot.get("nickname") or safe_nickname(entry.user_id)),
        "avatar": str(snapshot.get("avatar") or safe_avatar(entry.user_id)),
        "rank": int(entry.rank),
        "score": round(float(entry.score), 4),
        "xp_norm": round(float(snapshot.get("xp_norm") or 0.0), 4),
        "progress_norm": round(float(snapshot.get("progress_norm") or 0.0), 4),
        "activity_norm": round(float(snapshot.get("activity_norm") or 0.0), 4),
    }


def leaderboard_entries(db: Session, leaderboard_id: int) -> list[LeaderboardEntry]:
    return list(
        db.scalars(
            select(LeaderboardEntry)
            .where(LeaderboardEntry.leaderboard_id == leaderboard_id)
            .order_by(LeaderboardEntry.rank.asc(), LeaderboardEntry.user_id.asc())
        ).all()
    )


def top_entries(
    db: Session,
    leaderboard_id: int,
    *,
    limit: int,
) -> list[LeaderboardEntry]:
    safe_limit = max(1, min(TOP_LIMIT_MAX, limit))
    return list(
        db.scalars(
            select(LeaderboardEntry)
            .where(LeaderboardEntry.leaderboard_id == leaderboard_id)
            .order_by(LeaderboardEntry.rank.asc(), LeaderboardEntry.user_id.asc())
            .limit(safe_limit)
        ).all()
    )


def student_encouragement(rank: int | None) -> str:
    if rank is None:
        return "Сделай первые шаги в курсе, и рейтинг появится."
    if rank <= 3:
        return "Ты в топ-3 своей группы. Отличный темп!"
    if rank <= 5:
        return "Ты в топ-5. Продолжай в том же духе!"
    if rank <= 10:
        return "Ты в топ-10. Ещё немного и поднимешься выше!"
    return "Фокус на собственном росте: каждый завершённый шаг двигает тебя вверх."
