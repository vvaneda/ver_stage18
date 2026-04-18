def _register(client, email: str, role: str) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "strongpass123",
            "role": role,
        },
    )
    assert response.status_code == 201


def _login(client, email: str) -> str:
    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": "strongpass123",
        },
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def _create_published_lesson(client, teacher_token: str) -> tuple[int, int]:
    course = client.post(
        "/courses",
        json={"title": "Scratch Course", "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    module = client.post(
        f"/courses/{course['id']}/modules",
        json={"title": "Module", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    lesson = client.post(
        f"/courses/{course['id']}/modules/{module['id']}/lessons",
        json={"title": "Scratch Lesson", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    return course["id"], lesson["id"]


def _create_group_and_join(client, teacher_token: str, student_token: str, course_id: int) -> None:
    group = client.post(
        "/groups/teacher",
        json={"name": "1A"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert group.status_code == 201
    group_data = group.json()

    joined = client.post(
        "/groups/join",
        json={"join_code": group_data["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert joined.status_code == 200

    assigned = client.patch(
        f"/groups/teacher/{group_data['id']}/assign-course",
        json={"course_id": course_id},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert assigned.status_code == 200


def _create_group_and_join_with_id(client, teacher_token: str, student_token: str, course_id: int) -> int:
    group = client.post(
        "/groups/teacher",
        json={"name": "1A"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert group.status_code == 201
    group_data = group.json()

    joined = client.post(
        "/groups/join",
        json={"join_code": group_data["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert joined.status_code == 200

    assigned = client.patch(
        f"/groups/teacher/{group_data['id']}/assign-course",
        json={"course_id": course_id},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert assigned.status_code == 200
    return int(group_data["id"])


def _create_scratch_step(client, teacher_token: str, lesson_id: int, task_type: str) -> int:
    payload = {
        "title": "Scratch Task",
        "block_type": "scratch",
        "content": "<p>Собери проект</p>",
        "scratch_task_type": task_type,
        "order": 0,
    }
    if task_type == "scratch_structural":
        payload["scratch_rules"] = {
            "required_blocks": ["motion_movesteps"],
            "required_events": ["event_whenflagclicked"],
            "require_loop": True,
        }

    response = client.post(
        f"/lessons/{lesson_id}/steps",
        json=payload,
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _create_text_step(client, teacher_token: str, lesson_id: int, order: int = 0) -> int:
    response = client.post(
        f"/lessons/{lesson_id}/steps",
        json={
            "title": "Теория",
            "block_type": "text",
            "content": "<p>Прочитай и пойми</p>",
            "order": order,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _create_quiz(client, teacher_token: str, lesson_id: int, order: int = 1) -> dict:
    response = client.post(
        f"/lessons/{lesson_id}/quizzes",
        json={
            "question": "2 + 2 = ?",
            "order": order,
            "options": [
                {"text": "3", "is_correct": False, "order": 0},
                {"text": "4", "is_correct": True, "order": 1},
            ],
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 201
    return response.json()


def _scratch_project(opcodes: list[str]) -> dict:
    blocks = {f"b{index}": {"opcode": opcode} for index, opcode in enumerate(opcodes)}
    return {
        "targets": [{"name": "Sprite1", "blocks": blocks}],
        "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "test"},
    }


def test_structural_xp_and_progress_bar(client) -> None:
    _register(client, "teacher_xp_structural@example.com", "teacher")
    _register(client, "student_xp_structural@example.com", "student")
    teacher_token = _login(client, "teacher_xp_structural@example.com")
    student_token = _login(client, "student_xp_structural@example.com")

    course_id, lesson_id = _create_published_lesson(client, teacher_token)
    _create_group_and_join(client, teacher_token, student_token, course_id)
    step_id = _create_scratch_step(client, teacher_token, lesson_id, "scratch_structural")

    checked = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked", "motion_movesteps", "control_repeat"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert checked.status_code == 200
    assert checked.json()["result"] == "pass"

    progress = client.get(
        "/cabinet/student/progress",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert progress.status_code == 200
    data = progress.json()

    assert data["total_tasks"] == 1
    assert data["completed_tasks"] == 1
    assert data["progress_percent"] == 100
    assert data["total_xp"] == 100
    assert data["level"] == 2
    assert data["current_level_xp"] == 0
    assert data["tasks"][0]["status"] == "выполнено"
    assert data["tasks"][0]["xp_earned"] == 100


def test_creative_xp_after_teacher_review_with_delta_top_up(client) -> None:
    _register(client, "teacher_xp_creative@example.com", "teacher")
    _register(client, "student_xp_creative@example.com", "student")
    teacher_token = _login(client, "teacher_xp_creative@example.com")
    student_token = _login(client, "student_xp_creative@example.com")

    course_id, lesson_id = _create_published_lesson(client, teacher_token)
    _create_group_and_join(client, teacher_token, student_token, course_id)
    step_id = _create_scratch_step(client, teacher_token, lesson_id, "scratch_creative")

    submitted = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/submit",
        json={"project_json": _scratch_project(["event_whenflagclicked"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert submitted.status_code == 200
    submission_id = submitted.json()["id"]

    before_review = client.get(
        "/cabinet/student/progress",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert before_review.status_code == 200
    before_data = before_review.json()
    assert before_data["total_xp"] == 0
    assert before_data["tasks"][0]["status"] == "проверяется"

    first_review = client.post(
        f"/scratch-submissions/{submission_id}/review",
        json={"result": "needs_review", "score": 40, "feedback": "Добавь больше логики"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert first_review.status_code == 200

    mid_progress = client.get(
        "/cabinet/student/progress",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert mid_progress.status_code == 200
    mid_data = mid_progress.json()
    assert mid_data["total_xp"] == 40
    assert mid_data["tasks"][0]["status"] == "попробуй еще"
    assert mid_data["tasks"][0]["xp_earned"] == 40

    second_review = client.post(
        f"/scratch-submissions/{submission_id}/review",
        json={"result": "pass", "score": 100, "feedback": "Отлично!"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert second_review.status_code == 200

    after_progress = client.get(
        "/cabinet/student/progress",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert after_progress.status_code == 200
    after_data = after_progress.json()
    assert after_data["total_xp"] == 100
    assert after_data["level"] == 2
    assert after_data["current_level_xp"] == 0
    assert after_data["tasks"][0]["status"] == "выполнено"
    assert after_data["tasks"][0]["xp_earned"] == 100

    no_extra = client.post(
        f"/scratch-submissions/{submission_id}/review",
        json={"result": "pass", "score": 100, "feedback": "Супер"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert no_extra.status_code == 200

    unchanged = client.get(
        "/cabinet/student/progress",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert unchanged.status_code == 200
    unchanged_data = unchanged.json()
    assert unchanged_data["total_xp"] == 100


def test_xp_for_text_step_and_quiz_and_total_progress(client) -> None:
    _register(client, "teacher_xp_steps@example.com", "teacher")
    _register(client, "student_xp_steps@example.com", "student")
    teacher_token = _login(client, "teacher_xp_steps@example.com")
    student_token = _login(client, "student_xp_steps@example.com")

    course_id, lesson_id = _create_published_lesson(client, teacher_token)
    _create_group_and_join(client, teacher_token, student_token, course_id)
    _create_text_step(client, teacher_token, lesson_id, order=0)
    quiz = _create_quiz(client, teacher_token, lesson_id, order=1)
    correct_option_id = next(item["id"] for item in quiz["options"] if item["is_correct"])

    started = client.post(
        f"/lessons/{lesson_id}/start",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert started.status_code == 200

    next_step = client.post(
        f"/lessons/{lesson_id}/next",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert next_step.status_code == 200

    after_text = client.get(
        "/cabinet/student/progress",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert after_text.status_code == 200
    data_after_text = after_text.json()
    assert data_after_text["total_xp"] == 10
    assert data_after_text["progress_percent"] == 50

    quiz_submit = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": correct_option_id},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert quiz_submit.status_code == 200

    after_quiz = client.get(
        "/cabinet/student/progress",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert after_quiz.status_code == 200
    data_after_quiz = after_quiz.json()
    assert data_after_quiz["total_xp"] == 30
    assert data_after_quiz["current_level_xp"] == 30
    assert data_after_quiz["progress_percent"] == 100
    assert data_after_quiz["completed_tasks"] == data_after_quiz["total_tasks"] == 2


def test_student_cabinet_shows_only_current_or_active_tasks(client) -> None:
    _register(client, "teacher_visibility@example.com", "teacher")
    _register(client, "student_visibility@example.com", "student")
    teacher_token = _login(client, "teacher_visibility@example.com")
    student_token = _login(client, "student_visibility@example.com")

    course = client.post(
        "/courses",
        json={"title": "Visibility Course", "status": "published"},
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
    _create_scratch_step(client, teacher_token, lesson1["id"], "scratch_structural")
    _create_scratch_step(client, teacher_token, lesson2["id"], "scratch_structural")
    _create_group_and_join(client, teacher_token, student_token, course["id"])

    progress = client.get(
        "/cabinet/student/progress",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert progress.status_code == 200
    data = progress.json()
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["lesson_id"] == lesson1["id"]


def test_teacher_group_progress_matches_student_cabinet_progress(client) -> None:
    _register(client, "teacher_align@example.com", "teacher")
    _register(client, "student_align@example.com", "student")
    teacher_token = _login(client, "teacher_align@example.com")
    student_token = _login(client, "student_align@example.com")

    course_id, lesson_id = _create_published_lesson(client, teacher_token)
    _create_text_step(client, teacher_token, lesson_id, order=0)
    quiz = _create_quiz(client, teacher_token, lesson_id, order=1)
    step_id = _create_scratch_step(client, teacher_token, lesson_id, "scratch_structural")
    group_id = _create_group_and_join_with_id(client, teacher_token, student_token, course_id)

    start = client.post(
        f"/lessons/{lesson_id}/start",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert start.status_code == 200

    next_after_text = client.post(
        f"/lessons/{lesson_id}/next",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert next_after_text.status_code == 200

    correct_option_id = next(item["id"] for item in quiz["options"] if item["is_correct"])
    submit_quiz = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": correct_option_id},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert submit_quiz.status_code == 200

    check_scratch = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked", "motion_movesteps", "control_repeat"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert check_scratch.status_code == 200

    student_progress = client.get(
        "/cabinet/student/progress",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert student_progress.status_code == 200
    student_percent = student_progress.json()["progress_percent"]

    group_progress = client.get(
        f"/groups/teacher/{group_id}/progress",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert group_progress.status_code == 200
    rows = group_progress.json()["students"]
    assert len(rows) == 1
    teacher_percent = rows[0]["courses"][0]["progress_percent"]
    assert teacher_percent == student_percent
