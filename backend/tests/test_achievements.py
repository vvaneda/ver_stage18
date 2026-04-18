from datetime import UTC, datetime

from sqlalchemy import select

from app.db.session import get_db
from app.models.badge import UserBadge
from app.models.user import User
from app.services.achievements import AchievementEvent, process_user_achievement_event, update_streak_for_activity


def _register(client, email: str, role: str) -> None:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "strongpass123", "role": role},
    )
    assert response.status_code == 201


def _login(client, email: str) -> str:
    response = client.post("/auth/login", json={"email": email, "password": "strongpass123"})
    assert response.status_code == 200
    return response.json()["access_token"]


def _create_course_with_two_lessons(client, teacher_token: str) -> tuple[int, int, int]:
    course = client.post(
        "/courses",
        json={"title": "Achievements Course", "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    module = client.post(
        f"/courses/{course['id']}/modules",
        json={"title": "Module", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    lesson1 = client.post(
        f"/courses/{course['id']}/modules/{module['id']}/lessons",
        json={"title": "Lesson 1", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    lesson2 = client.post(
        f"/courses/{course['id']}/modules/{module['id']}/lessons",
        json={"title": "Lesson 2", "order": 1, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    return int(course["id"]), int(lesson1["id"]), int(lesson2["id"])


def _join_group_and_assign_course(client, teacher_token: str, student_token: str, course_id: int) -> None:
    group = client.post(
        "/groups/teacher",
        json={"name": "3A"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert group.status_code == 201
    group_id = group.json()["id"]
    join_code = group.json()["join_code"]

    joined = client.post(
        "/groups/join",
        json={"join_code": join_code},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert joined.status_code == 200

    assigned = client.patch(
        f"/groups/teacher/{group_id}/assign-course",
        json={"course_id": course_id},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert assigned.status_code == 200


def _scratch_project(opcodes: list[str]) -> dict:
    blocks = {f"b{index}": {"opcode": opcode} for index, opcode in enumerate(opcodes)}
    return {
        "targets": [{"name": "Sprite1", "blocks": blocks}],
        "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "test"},
    }


def _session_for_test_client(client):
    override = client.app.dependency_overrides[get_db]
    generator = override()
    session = next(generator)
    return session, generator


def test_badges_and_popup_are_idempotent_and_based_on_real_events(client) -> None:
    _register(client, "teacher_badges@example.com", "teacher")
    _register(client, "student_badges@example.com", "student")
    teacher_token = _login(client, "teacher_badges@example.com")
    student_token = _login(client, "student_badges@example.com")

    course_id, lesson1_id, lesson2_id = _create_course_with_two_lessons(client, teacher_token)
    _join_group_and_assign_course(client, teacher_token, student_token, course_id)

    step1 = client.post(
        f"/lessons/{lesson1_id}/steps",
        json={"title": "Theory", "block_type": "text", "content": "read", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert step1.status_code == 201

    quiz = client.post(
        f"/lessons/{lesson1_id}/quizzes",
        json={
            "question": "2 + 2 = ?",
            "order": 1,
            "options": [
                {"text": "3", "is_correct": False, "order": 0},
                {"text": "4", "is_correct": True, "order": 1},
            ],
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert quiz.status_code == 201
    quiz_data = quiz.json()
    correct_option = next(item["id"] for item in quiz_data["options"] if item["is_correct"])

    scratch_step = client.post(
        f"/lessons/{lesson2_id}/steps",
        json={
            "title": "Scratch",
            "block_type": "scratch",
            "content": "do scratch",
            "scratch_task_type": "scratch_structural",
            "scratch_rules": {
                "required_blocks": ["motion_movesteps"],
                "required_events": ["event_whenflagclicked"],
                "require_loop": True,
            },
            "order": 0,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert scratch_step.status_code == 201
    scratch_step_id = scratch_step.json()["id"]

    assert client.post(f"/lessons/{lesson1_id}/start", headers={"Authorization": f"Bearer {student_token}"}).status_code == 200
    assert client.post(f"/lessons/{lesson1_id}/next", headers={"Authorization": f"Bearer {student_token}"}).status_code == 200

    quiz_submit = client.post(
        f"/lessons/{lesson1_id}/quizzes/{quiz_data['id']}/submit",
        json={"selected_option_id": correct_option},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert quiz_submit.status_code == 200
    assert quiz_submit.json()["correct"] is True

    check = client.post(
        f"/lessons/{lesson2_id}/scratch-steps/{scratch_step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked", "motion_movesteps", "control_repeat"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert check.status_code == 200
    assert check.json()["result"] == "pass"

    achievements = client.get("/achievements/student", headers={"Authorization": f"Bearer {student_token}"})
    assert achievements.status_code == 200
    codes = [item["code"] for item in achievements.json()["badges"]]

    assert "discover_first_quiz" in codes
    assert "discover_first_lesson" in codes
    assert "discover_first_scratch" in codes
    assert "discover_first_level_up" in codes

    repeat_quiz = client.post(
        f"/lessons/{lesson1_id}/quizzes/{quiz_data['id']}/submit",
        json={"selected_option_id": correct_option},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert repeat_quiz.status_code == 200

    repeat_scratch = client.post(
        f"/lessons/{lesson2_id}/scratch-steps/{scratch_step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked", "motion_movesteps", "control_repeat"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert repeat_scratch.status_code == 200

    achievements_again = client.get("/achievements/student", headers={"Authorization": f"Bearer {student_token}"})
    assert achievements_again.status_code == 200
    codes_again = [item["code"] for item in achievements_again.json()["badges"]]
    assert len(codes_again) == len(set(codes_again))

    popup_first = client.get("/achievements/student/new", headers={"Authorization": f"Bearer {student_token}"})
    assert popup_first.status_code == 200
    assert len(popup_first.json()["items"]) >= 1

    popup_second = client.get("/achievements/student/new", headers={"Authorization": f"Bearer {student_token}"})
    assert popup_second.status_code == 200
    assert popup_second.json()["items"] == []

    streak = client.get("/achievements/student/streak", headers={"Authorization": f"Bearer {student_token}"})
    assert streak.status_code == 200
    assert streak.json()["current_streak"] == 1
    assert streak.json()["longest_streak"] == 1


def test_streak_rules_growth_same_day_and_gap(client) -> None:
    _register(client, "student_streak_service@example.com", "student")
    token = _login(client, "student_streak_service@example.com")

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    user_id = me.json()["id"]

    session, generator = _session_for_test_client(client)
    user = session.get(User, user_id)
    assert user is not None

    changed = update_streak_for_activity(user, datetime(2026, 4, 10, tzinfo=UTC).date())
    assert changed is True
    assert user.current_streak == 1
    assert user.longest_streak == 1

    same_day = update_streak_for_activity(user, datetime(2026, 4, 10, 12, tzinfo=UTC).date())
    assert same_day is False
    assert user.current_streak == 1

    next_day = update_streak_for_activity(user, datetime(2026, 4, 11, tzinfo=UTC).date())
    assert next_day is True
    assert user.current_streak == 2
    assert user.longest_streak == 2

    gap = update_streak_for_activity(user, datetime(2026, 4, 13, tzinfo=UTC).date())
    assert gap is True
    assert user.current_streak == 1
    assert user.longest_streak == 2
    session.close()
    next(generator, None)


def test_streak_timezone_boundary_moscow(client) -> None:
    _register(client, "student_tz_boundary@example.com", "student")
    token = _login(client, "student_tz_boundary@example.com")

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    user_id = me.json()["id"]

    session, generator = _session_for_test_client(client)
    user = session.get(User, user_id)
    assert user is not None

    process_user_achievement_event(
        db=session,
        user=user,
        event=AchievementEvent.QUIZ_SUCCESS,
        timezone_name="Europe/Moscow",
        occurred_at=datetime(2026, 4, 10, 20, 30, tzinfo=UTC),
    )
    process_user_achievement_event(
        db=session,
        user=user,
        event=AchievementEvent.QUIZ_SUCCESS,
        timezone_name="Europe/Moscow",
        occurred_at=datetime(2026, 4, 10, 22, 30, tzinfo=UTC),
    )

    assert user.current_streak == 2
    assert user.longest_streak == 2
    session.close()
    next(generator, None)


def test_regression_xp_rewards_still_single_issue_per_quiz(client) -> None:
    _register(client, "teacher_regression_ach@example.com", "teacher")
    _register(client, "student_regression_ach@example.com", "student")
    teacher_token = _login(client, "teacher_regression_ach@example.com")
    student_token = _login(client, "student_regression_ach@example.com")

    course_id, lesson1_id, _ = _create_course_with_two_lessons(client, teacher_token)
    _join_group_and_assign_course(client, teacher_token, student_token, course_id)

    step = client.post(
        f"/lessons/{lesson1_id}/steps",
        json={"title": "Theory", "block_type": "text", "content": "read", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert step.status_code == 201

    quiz = client.post(
        f"/lessons/{lesson1_id}/quizzes",
        json={
            "question": "2 + 2 = ?",
            "order": 1,
            "options": [
                {"text": "3", "is_correct": False, "order": 0},
                {"text": "4", "is_correct": True, "order": 1},
            ],
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert quiz.status_code == 201
    quiz_data = quiz.json()
    correct_option = next(item["id"] for item in quiz_data["options"] if item["is_correct"])

    assert client.post(f"/lessons/{lesson1_id}/start", headers={"Authorization": f"Bearer {student_token}"}).status_code == 200
    assert client.post(f"/lessons/{lesson1_id}/next", headers={"Authorization": f"Bearer {student_token}"}).status_code == 200

    first = client.post(
        f"/lessons/{lesson1_id}/quizzes/{quiz_data['id']}/submit",
        json={"selected_option_id": correct_option},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert first.status_code == 200

    second = client.post(
        f"/lessons/{lesson1_id}/quizzes/{quiz_data['id']}/submit",
        json={"selected_option_id": correct_option},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert second.status_code == 200

    progress = client.get("/cabinet/student/progress", headers={"Authorization": f"Bearer {student_token}"})
    assert progress.status_code == 200
    assert progress.json()["total_xp"] == 30

    session, generator = _session_for_test_client(client)
    me = session.scalar(select(User).where(User.email == "student_regression_ach@example.com"))
    assert me is not None

    badges = list(session.scalars(select(UserBadge).where(UserBadge.user_id == me.id)).all())
    unique_pairs = {(item.user_id, item.badge_id) for item in badges}
    assert len(unique_pairs) == len(badges)
    session.close()
    next(generator, None)
