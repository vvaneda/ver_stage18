from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.models.course import ContentStatus, Course, CourseModule, Lesson, LessonQuiz, LessonQuizOption, LessonStep, StepBlockType
from app.models.engagement import EngagementEvent, EngagementSnapshot
from app.models.group import Group
from app.models.shop import Item, ItemCategory
from app.models.user import User, UserRole
from app.services.engagement_events import EngagementEventType, track_engagement_event
from app.services.engagement_metrics import calculate_student_engagement, upsert_engagement_snapshot


def _seed_student_with_course(db_session):
    teacher = User(email="t-eng@example.com", password_hash="hash", role=UserRole.TEACHER)
    student = User(email="s-eng@example.com", password_hash="hash", role=UserRole.STUDENT, current_streak=5)
    db_session.add_all([teacher, student])
    db_session.flush()

    group = Group(name="4A", join_code="AAA111", teacher_id=teacher.id)
    db_session.add(group)
    db_session.flush()
    student.group_id = group.id

    course = Course(title="C", status=ContentStatus.PUBLISHED, author_id=teacher.id)
    db_session.add(course)
    db_session.flush()

    module = CourseModule(course_id=course.id, title="M", status=ContentStatus.PUBLISHED, order=0)
    db_session.add(module)
    db_session.flush()

    lesson = Lesson(module_id=module.id, title="L", status=ContentStatus.PUBLISHED, order=0)
    db_session.add(lesson)
    db_session.flush()

    step = LessonStep(lesson_id=lesson.id, title="S1", block_type=StepBlockType.TEXT, content="x", order=0)
    quiz = LessonQuiz(lesson_id=lesson.id, question="Q", order=1)
    db_session.add_all([step, quiz])
    db_session.flush()

    db_session.add_all(
        [
            LessonQuizOption(quiz_id=quiz.id, text="OK", is_correct=True, order=0),
            LessonQuizOption(quiz_id=quiz.id, text="BAD", is_correct=False, order=1),
        ]
    )

    group.assigned_course_id = course.id
    db_session.add(Item(code="hat_test", name="Hat", description="d", category=ItemCategory.HAT, price_xp=5, asset_key="hat_1", is_active=True, sort_order=1))

    db_session.commit()
    return student, lesson, step, quiz


def test_event_creation_persists_row(db_session):
    student, lesson, _, quiz = _seed_student_with_course(db_session)
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.QUIZ_ATTEMPT,
        group_id=student.group_id,
        lesson_id=lesson.id,
        quiz_id=quiz.id,
        payload={"is_correct": False, "attempt_number": 1},
    )
    db_session.commit()

    row = db_session.scalar(select(EngagementEvent).where(EngagementEvent.user_id == student.id))
    assert row is not None
    assert row.event_type == EngagementEventType.QUIZ_ATTEMPT.value
    assert row.quiz_id == quiz.id
    assert row.payload.get("is_correct") is False


def test_component_calculation_and_normalization(db_session):
    student, lesson, step, quiz = _seed_student_with_course(db_session)
    now = datetime.now(UTC)

    for index in range(4):
        track_engagement_event(
            db_session,
            user_id=student.id,
            event_type=EngagementEventType.LOGIN,
            group_id=student.group_id,
            occurred_at=now - timedelta(days=index),
        )

    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.STEP_COMPLETED,
        group_id=student.group_id,
        lesson_id=lesson.id,
        step_id=step.id,
    )
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.QUIZ_ATTEMPT,
        group_id=student.group_id,
        lesson_id=lesson.id,
        quiz_id=quiz.id,
        payload={"is_correct": False, "attempt_number": 1},
    )
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.HINT_USED,
        group_id=student.group_id,
        lesson_id=lesson.id,
        quiz_id=quiz.id,
    )
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.QUIZ_ATTEMPT,
        group_id=student.group_id,
        lesson_id=lesson.id,
        quiz_id=quiz.id,
        payload={"is_correct": True, "attempt_number": 2},
    )
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.QUIZ_PASSED,
        group_id=student.group_id,
        lesson_id=lesson.id,
        quiz_id=quiz.id,
    )
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.REWARD_EARNED,
        group_id=student.group_id,
        payload={"amount_xp": 10},
    )
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.OPTIONAL_ACTIVITY,
        group_id=student.group_id,
        payload={"action": "shop_purchase"},
    )
    db_session.commit()

    result = calculate_student_engagement(db_session, student)
    assert 0 <= result.components.b <= 1
    assert 0 <= result.components.c <= 1
    assert 0 <= result.components.e <= 1
    assert 0 <= result.m_lin <= 1
    assert 0 <= result.m_f <= 100
    assert result.components.b2 > 0
    assert result.components.c1 > 0


def test_repeatable_result_and_snapshot_upsert(db_session):
    student, lesson, _, quiz = _seed_student_with_course(db_session)
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.LOGIN,
        group_id=student.group_id,
    )
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.QUIZ_ATTEMPT,
        group_id=student.group_id,
        lesson_id=lesson.id,
        quiz_id=quiz.id,
        payload={"is_correct": True, "attempt_number": 1},
    )
    track_engagement_event(
        db_session,
        user_id=student.id,
        event_type=EngagementEventType.QUIZ_PASSED,
        group_id=student.group_id,
        lesson_id=lesson.id,
        quiz_id=quiz.id,
    )
    db_session.commit()

    first = calculate_student_engagement(db_session, student)
    second = calculate_student_engagement(db_session, student)
    assert round(first.m_f, 5) == round(second.m_f, 5)
    assert round(first.m_lin, 5) == round(second.m_lin, 5)

    snap_1 = upsert_engagement_snapshot(db_session, student, first)
    snap_2 = upsert_engagement_snapshot(db_session, student, second)
    db_session.commit()

    assert snap_1.id == snap_2.id
    total = int(db_session.scalar(select(func.count(EngagementSnapshot.id))) or 0)
    assert total == 1
