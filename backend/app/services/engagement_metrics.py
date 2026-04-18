from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models.course import ContentStatus, Course, CourseModule, Lesson, LessonQuiz, LessonQuizAttempt, LessonStep
from app.models.engagement import EngagementEvent, EngagementSnapshot
from app.models.group import Group
from app.models.scratch_submission import ScratchSubmission
from app.models.shop import Item, XpTransaction, XpTransactionType
from app.models.user import User, UserRole
from app.services.engagement_events import EngagementEventType
from app.services.engagement_fuzzy import clamp01, mamdani_inference
from app.services.gamification import calculate_course_unit_progress

EPSILON = 1e-6
ALPHA = (0.35, 0.45, 0.20)
BETA = (0.45, 0.35, 0.20)
GAMMA = (0.35, 0.30, 0.35)
DEFAULT_STREAK_TARGET = 7
OPTIONAL_ACTIVITY_TARGET = 5
DEFAULT_WINDOW_DAYS = 14


@dataclass(frozen=True)
class ObservationWindow:
    start_date: date
    end_date: date


@dataclass(frozen=True)
class EngagementComponents:
    b: float
    c: float
    e: float
    b1: float
    b2: float
    b3: float
    c1: float
    c2: float
    c3: float
    e1: float
    e2: float
    e3: float


@dataclass(frozen=True)
class EngagementResult:
    components: EngagementComponents
    m_lin: float
    m_f: float
    category: str
    category_label: str
    risk_level: str
    risk_flags: list[str]


def build_observation_window(window_days: int, now: datetime | None = None) -> ObservationWindow:
    safe_days = max(1, int(window_days or DEFAULT_WINDOW_DAYS))
    anchor = (now or datetime.now(UTC)).date()
    start = anchor - timedelta(days=safe_days - 1)
    return ObservationWindow(start_date=start, end_date=anchor)


def _window_bounds(window: ObservationWindow) -> tuple[datetime, datetime]:
    lower = datetime.combine(window.start_date, datetime.min.time(), tzinfo=UTC)
    upper = datetime.combine(window.end_date + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    return lower, upper


def _fetch_events(db: Session, user_id: int, window: ObservationWindow) -> list[EngagementEvent]:
    lower, upper = _window_bounds(window)
    return list(
        db.scalars(
            select(EngagementEvent)
            .where(
                EngagementEvent.user_id == user_id,
                and_(EngagementEvent.occurred_at >= lower, EngagementEvent.occurred_at < upper),
            )
            .order_by(EngagementEvent.occurred_at.asc(), EngagementEvent.id.asc())
        ).all()
    )


def _available_units_for_student(db: Session, student: User) -> int:
    if student.group_id is None:
        return 0
    group = db.get(Group, student.group_id)
    if group is None or group.assigned_course_id is None:
        return 0
    course = db.scalar(
        select(Course).where(
            Course.id == group.assigned_course_id,
            Course.status == ContentStatus.PUBLISHED,
        )
    )
    if course is None:
        return 0

    lesson_ids = [
        item
        for (item,) in db.execute(
            select(Lesson.id)
            .join(CourseModule, CourseModule.id == Lesson.module_id)
            .where(
                CourseModule.course_id == course.id,
                CourseModule.status == ContentStatus.PUBLISHED,
                Lesson.status == ContentStatus.PUBLISHED,
            )
        ).all()
    ]
    if not lesson_ids:
        return 0

    steps_count = int(db.scalar(select(func.count(LessonStep.id)).where(LessonStep.lesson_id.in_(lesson_ids))) or 0)
    quizzes_count = int(db.scalar(select(func.count(LessonQuiz.id)).where(LessonQuiz.lesson_id.in_(lesson_ids))) or 0)
    return steps_count + quizzes_count


def _indicator_category_for_score(score: float) -> tuple[str, str]:
    value = max(0.0, min(100.0, float(score)))
    if value < 25:
        return "critical", "критически низкая вовлеченность"
    if value < 45:
        return "low", "низкая вовлеченность"
    if value < 65:
        return "moderate", "умеренная вовлеченность"
    if value < 85:
        return "high", "высокая вовлеченность"
    return "very_high", "очень высокая вовлеченность"


def _safe_ratio(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return clamp01(numerator / denominator)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _calculate_c2_from_attempts(events: list[EngagementEvent], c1_value: float, window: ObservationWindow) -> float:
    # Substitute для (S_post - S_pre)/(1 - S_pre):
    # в проекте пока нет отдельной входной/итоговой диагностики,
    # поэтому S_pre и S_post считаются по точности попыток
    # в первой и второй половине окна наблюдения.
    attempts = [
        event
        for event in events
        if event.event_type in {
            EngagementEventType.QUIZ_ATTEMPT.value,
            EngagementEventType.SCRATCH_CHECK_PASS.value,
            EngagementEventType.SCRATCH_CHECK_FAIL.value,
            EngagementEventType.SCRATCH_REVIEW_PASS.value,
            EngagementEventType.SCRATCH_REVIEW_FAIL.value,
        }
    ]

    if not attempts:
        return 0.0

    midpoint = datetime.combine(window.start_date, datetime.min.time(), tzinfo=UTC) + (
        datetime.combine(window.end_date + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
        - datetime.combine(window.start_date, datetime.min.time(), tzinfo=UTC)
    ) / 2

    pre_attempts = [event for event in attempts if _as_utc(event.occurred_at) < midpoint]
    post_attempts = [event for event in attempts if _as_utc(event.occurred_at) >= midpoint]

    def _is_correct(event: EngagementEvent) -> int:
        if event.event_type == EngagementEventType.QUIZ_ATTEMPT.value:
            return 1 if bool(event.payload.get("is_correct")) else 0
        return 1 if event.event_type in {
            EngagementEventType.SCRATCH_CHECK_PASS.value,
            EngagementEventType.SCRATCH_REVIEW_PASS.value,
        } else 0

    s_pre = (sum(_is_correct(event) for event in pre_attempts) / len(pre_attempts)) if pre_attempts else c1_value
    s_post = (sum(_is_correct(event) for event in post_attempts) / len(post_attempts)) if post_attempts else c1_value

    denom = max(EPSILON, 1.0 - s_pre)
    return clamp01((s_post - s_pre) / denom)


def _return_after_fail(events: list[EngagementEvent]) -> tuple[int, int]:
    failures: dict[str, bool] = {}
    success_after_fail = 0
    fail_count = 0

    for event in events:
        task_key: str | None = None
        is_failure = False
        is_success = False

        if event.event_type == EngagementEventType.QUIZ_ATTEMPT.value:
            quiz_id = event.quiz_id or int(event.payload.get("quiz_id") or 0)
            task_key = f"quiz:{quiz_id}" if quiz_id else None
            is_failure = not bool(event.payload.get("is_correct"))
            is_success = bool(event.payload.get("is_correct"))
        elif event.event_type in {EngagementEventType.SCRATCH_CHECK_FAIL.value, EngagementEventType.SCRATCH_REVIEW_FAIL.value}:
            step_id = event.step_id or int(event.payload.get("step_id") or 0)
            task_key = f"step:{step_id}" if step_id else None
            is_failure = True
        elif event.event_type in {EngagementEventType.SCRATCH_CHECK_PASS.value, EngagementEventType.SCRATCH_REVIEW_PASS.value}:
            step_id = event.step_id or int(event.payload.get("step_id") or 0)
            task_key = f"step:{step_id}" if step_id else None
            is_success = True

        if task_key is None:
            continue

        if is_failure:
            fail_count += 1
            failures[task_key] = True
            continue

        if is_success and failures.get(task_key):
            success_after_fail += 1
            failures[task_key] = False

    return success_after_fail, fail_count


def _build_risk_flags(result: EngagementResult, previous_m_f: float | None) -> list[str]:
    flags: list[str] = []
    if result.m_f < 45:
        flags.append("M_f ниже 45: риск снижения вовлеченности")
    if previous_m_f is not None and (previous_m_f - result.m_f) >= 15:
        flags.append("Резкое падение M_f относительно предыдущего окна")
    if result.components.b < 0.4 and result.components.e >= 0.6:
        flags.append("Низкий B при нормальном/высоком E")
    if result.components.c < 0.45 and result.components.e >= 0.65:
        flags.append("Низкий C при высокой игровой активности")
    return flags


def _risk_level(flags: list[str]) -> str:
    if len(flags) >= 3:
        return "high"
    if len(flags) >= 1:
        return "medium"
    return "low"


def calculate_student_engagement(
    db: Session,
    student: User,
    *,
    window_days: int = DEFAULT_WINDOW_DAYS,
    now: datetime | None = None,
    previous_m_f: float | None = None,
) -> EngagementResult:
    window = build_observation_window(window_days=window_days, now=now)
    events = _fetch_events(db, student.id, window)

    active_days = {event.occurred_at.date() for event in events}
    d_act = len(active_days)
    t_days = max(1, window_days)
    b1 = _safe_ratio(d_act, t_days)

    completed_task_keys: set[str] = set()
    for event in events:
        if event.event_type == EngagementEventType.STEP_COMPLETED.value and event.step_id:
            completed_task_keys.add(f"step:{event.step_id}")
        if event.event_type == EngagementEventType.QUIZ_PASSED.value and event.quiz_id:
            completed_task_keys.add(f"quiz:{event.quiz_id}")
        if event.event_type in {EngagementEventType.SCRATCH_CHECK_PASS.value, EngagementEventType.SCRATCH_REVIEW_PASS.value}:
            step_id = event.step_id or int(event.payload.get("step_id") or 0)
            if step_id:
                completed_task_keys.add(f"step:{step_id}")
    n_comp = len(completed_task_keys)
    n_avail = _available_units_for_student(db, student)
    b2 = _safe_ratio(n_comp, n_avail)

    n_return, n_fail = _return_after_fail(events)
    b3 = clamp01(n_return / (n_fail + EPSILON))

    b_value = clamp01((ALPHA[0] * b1) + (ALPHA[1] * b2) + (ALPHA[2] * b3))

    n_try = 0
    n_correct = 0
    for event in events:
        if event.event_type == EngagementEventType.QUIZ_ATTEMPT.value:
            n_try += 1
            n_correct += 1 if bool(event.payload.get("is_correct")) else 0
        elif event.event_type in {
            EngagementEventType.SCRATCH_CHECK_PASS.value,
            EngagementEventType.SCRATCH_CHECK_FAIL.value,
            EngagementEventType.SCRATCH_REVIEW_PASS.value,
            EngagementEventType.SCRATCH_REVIEW_FAIL.value,
        }:
            n_try += 1
            if event.event_type in {EngagementEventType.SCRATCH_CHECK_PASS.value, EngagementEventType.SCRATCH_REVIEW_PASS.value}:
                n_correct += 1

    c1 = _safe_ratio(n_correct, n_try)
    c2 = _calculate_c2_from_attempts(events, c1, window)

    n_hint = sum(1 for event in events if event.event_type == EngagementEventType.HINT_USED.value)
    # N_max_hint: прозрачная нормировка через число попыток в окне.
    n_max_hint = max(1, n_try)
    c3 = clamp01(1.0 - (n_hint / n_max_hint))

    c_value = clamp01((BETA[0] * c1) + (BETA[1] * c2) + (BETA[2] * c3))

    e1 = clamp01((int(student.current_streak or 0)) / DEFAULT_STREAK_TARGET)

    n_opt = sum(1 for event in events if event.event_type == EngagementEventType.OPTIONAL_ACTIVITY.value)
    n_avail_opt = optional_activity_capacity(db)
    e2 = _safe_ratio(n_opt, n_avail_opt)

    reward_events = [event for event in events if event.event_type == EngagementEventType.REWARD_EARNED.value]
    login_events = [event for event in events if event.event_type == EngagementEventType.LOGIN.value]

    n_reward = len(reward_events)
    n_return_after_reward = 0
    for reward in reward_events:
        reward_at = _as_utc(reward.occurred_at)
        reward_deadline = reward_at + timedelta(days=2)
        if any(reward_at < _as_utc(login.occurred_at) <= reward_deadline for login in login_events):
            n_return_after_reward += 1

    e3 = clamp01(1.0 - abs(n_return_after_reward - n_reward) / (n_reward + EPSILON))
    e_value = clamp01((GAMMA[0] * e1) + (GAMMA[1] * e2) + (GAMMA[2] * e3))

    m_lin = clamp01((0.35 * b_value) + (0.40 * c_value) + (0.25 * e_value))
    m_f = mamdani_inference(b_value, c_value, e_value)
    category, category_label = _indicator_category_for_score(m_f)

    components = EngagementComponents(
        b=b_value,
        c=c_value,
        e=e_value,
        b1=b1,
        b2=b2,
        b3=b3,
        c1=c1,
        c2=c2,
        c3=c3,
        e1=e1,
        e2=e2,
        e3=e3,
    )

    base = EngagementResult(
        components=components,
        m_lin=m_lin,
        m_f=m_f,
        category=category,
        category_label=category_label,
        risk_level="low",
        risk_flags=[],
    )
    flags = _build_risk_flags(base, previous_m_f)

    return EngagementResult(
        components=components,
        m_lin=m_lin,
        m_f=m_f,
        category=category,
        category_label=category_label,
        risk_level=_risk_level(flags),
        risk_flags=flags,
    )


def upsert_engagement_snapshot(
    db: Session,
    student: User,
    result: EngagementResult,
    *,
    window_days: int = DEFAULT_WINDOW_DAYS,
    now: datetime | None = None,
) -> EngagementSnapshot:
    window = build_observation_window(window_days=window_days, now=now)
    snapshot = db.scalar(
        select(EngagementSnapshot).where(
            EngagementSnapshot.user_id == student.id,
            EngagementSnapshot.window_start == window.start_date,
            EngagementSnapshot.window_end == window.end_date,
        )
    )
    if snapshot is None:
        snapshot = EngagementSnapshot(
            user_id=student.id,
            group_id=student.group_id,
            window_start=window.start_date,
            window_end=window.end_date,
            computed_at=now or datetime.now(UTC),
            b_value=result.components.b,
            c_value=result.components.c,
            e_value=result.components.e,
            m_lin=result.m_lin,
            m_f=result.m_f,
            b1=result.components.b1,
            b2=result.components.b2,
            b3=result.components.b3,
            c1=result.components.c1,
            c2=result.components.c2,
            c3=result.components.c3,
            e1=result.components.e1,
            e2=result.components.e2,
            e3=result.components.e3,
            engagement_category=result.category,
            risk_level=result.risk_level,
            risk_flags=result.risk_flags,
        )
    else:
        snapshot.group_id = student.group_id
        snapshot.computed_at = now or datetime.now(UTC)
        snapshot.b_value = result.components.b
        snapshot.c_value = result.components.c
        snapshot.e_value = result.components.e
        snapshot.m_lin = result.m_lin
        snapshot.m_f = result.m_f
        snapshot.b1 = result.components.b1
        snapshot.b2 = result.components.b2
        snapshot.b3 = result.components.b3
        snapshot.c1 = result.components.c1
        snapshot.c2 = result.components.c2
        snapshot.c3 = result.components.c3
        snapshot.e1 = result.components.e1
        snapshot.e2 = result.components.e2
        snapshot.e3 = result.components.e3
        snapshot.engagement_category = result.category
        snapshot.risk_level = result.risk_level
        snapshot.risk_flags = result.risk_flags

    db.add(snapshot)
    db.flush()
    return snapshot


def list_student_snapshots(
    db: Session,
    student_id: int,
    *,
    limit: int = 12,
) -> list[EngagementSnapshot]:
    items = list(
        db.scalars(
            select(EngagementSnapshot)
            .where(EngagementSnapshot.user_id == student_id)
            .order_by(EngagementSnapshot.window_end.desc(), EngagementSnapshot.computed_at.desc())
            .limit(max(1, limit))
        ).all()
    )
    return list(reversed(items))


def get_previous_snapshot_mf(
    db: Session,
    student_id: int,
    *,
    window_days: int,
    now: datetime | None = None,
) -> float | None:
    window = build_observation_window(window_days=window_days, now=now)
    previous_end = window.start_date - timedelta(days=1)
    previous_start = previous_end - timedelta(days=window_days - 1)
    snapshot = db.scalar(
        select(EngagementSnapshot)
        .where(
            EngagementSnapshot.user_id == student_id,
            EngagementSnapshot.window_start == previous_start,
            EngagementSnapshot.window_end == previous_end,
        )
        .order_by(EngagementSnapshot.computed_at.desc())
    )
    return float(snapshot.m_f) if snapshot is not None else None


def ensure_teacher_group_or_404(db: Session, teacher_id: int, group_id: int) -> Group | None:
    return db.scalar(select(Group).where(Group.id == group_id, Group.teacher_id == teacher_id))


def teacher_group_students(db: Session, group_id: int) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .where(User.group_id == group_id, User.role == UserRole.STUDENT)
            .order_by(User.id.asc())
        ).all()
    )


def student_progress_percent(db: Session, student: User) -> int:
    if student.group_id is None:
        return 0
    group = db.get(Group, student.group_id)
    if group is None or group.assigned_course_id is None:
        return 0
    _, _, percent = calculate_course_unit_progress(db=db, user_id=student.id, course_id=group.assigned_course_id)
    return int(percent)


def student_recent_submissions(db: Session, student_id: int, limit: int = 5) -> list[tuple[ScratchSubmission, int]]:
    return list(
        db.execute(
            select(ScratchSubmission, LessonStep.lesson_id)
            .join(LessonStep, LessonStep.id == ScratchSubmission.task_id)
            .where(ScratchSubmission.user_id == student_id)
            .order_by(ScratchSubmission.created_at.desc(), ScratchSubmission.id.desc())
            .limit(max(1, limit))
        ).all()
    )


def student_recent_quiz_attempts(db: Session, student_id: int, limit: int = 5) -> list[LessonQuizAttempt]:
    return list(
        db.scalars(
            select(LessonQuizAttempt)
            .where(LessonQuizAttempt.student_id == student_id)
            .order_by(LessonQuizAttempt.created_at.desc(), LessonQuizAttempt.id.desc())
            .limit(max(1, limit))
        ).all()
    )


def build_interpretation_lines(result: EngagementResult) -> list[str]:
    lines: list[str] = []
    if result.components.b >= 0.6 and result.components.c < 0.45:
        lines.append("Ученик активен, но освоение материала пока ниже ожидаемого.")
    if result.components.c >= 0.65 and result.components.b < 0.45:
        lines.append("Ученик решает задания успешно, но ему не хватает регулярности.")
    if result.components.b >= 0.6 and result.components.c >= 0.6 and result.components.e >= 0.6:
        lines.append("Профиль вовлеченности устойчивый: активность, качество и мотивация сбалансированы.")
    if result.risk_level != "low":
        lines.append("Есть признаки зоны риска, стоит обсудить индивидуальный план поддержки.")
    if not lines:
        lines.append("Текущая вовлеченность стабильна без выраженных рисков.")
    return lines


def optional_activity_capacity(db: Session) -> int:
    # Нормировка e2: в текущей версии платформы optional-активности представлены
    # добровольными действиями в магазине/кастомизации. В качестве N_avail_opt
    # берется ограниченная емкость из активного каталога, но не меньше константы 5.
    catalog = int(db.scalar(select(func.count(Item.id)).where(Item.is_active.is_(True))) or 0)
    return max(OPTIONAL_ACTIVITY_TARGET, min(20, catalog))


def reward_count_from_transactions(db: Session, student_id: int, window: ObservationWindow) -> int:
    lower, upper = _window_bounds(window)
    return int(
        db.scalar(
            select(func.count(XpTransaction.id)).where(
                XpTransaction.user_id == student_id,
                XpTransaction.tx_type == XpTransactionType.EARN,
                and_(XpTransaction.created_at >= lower, XpTransaction.created_at < upper),
            )
        )
        or 0
    )
