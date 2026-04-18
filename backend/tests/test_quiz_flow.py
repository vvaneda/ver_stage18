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


def _create_published_lesson(client, teacher_token: str) -> int:
    course = client.post(
        "/courses",
        json={"title": "Course", "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    module = client.post(
        f"/courses/{course['id']}/modules",
        json={"title": "Module", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    lesson = client.post(
        f"/courses/{course['id']}/modules/{module['id']}/lessons",
        json={"title": "Lesson", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    return lesson["id"]


def _create_quiz(client, teacher_token: str, lesson_id: int, hint: str | None = None) -> dict:
    quiz = client.post(
        f"/lessons/{lesson_id}/quizzes",
        json={
            "question": "2 + 2 = ?",
            "hint": hint,
            "order": 0,
            "options": [
                {"text": "3", "is_correct": False, "order": 0},
                {"text": "4", "is_correct": True, "order": 1},
            ],
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert quiz.status_code == 201
    return quiz.json()


def test_teacher_can_create_quiz_task(client) -> None:
    _register(client, "teacher_quiz_create@example.com", "teacher")
    teacher_token = _login(client, "teacher_quiz_create@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)
    created = _create_quiz(client, teacher_token, lesson_id)

    assert created["question"] == "2 + 2 = ?"
    assert len(created["options"]) == 2
    assert sum(1 for option in created["options"] if option["is_correct"]) == 1

    listed = client.get(
        f"/lessons/{lesson_id}/quizzes/manage",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == created["id"]


def test_quiz_supports_up_to_ten_options(client) -> None:
    _register(client, "teacher_quiz_options@example.com", "teacher")
    teacher_token = _login(client, "teacher_quiz_options@example.com")
    lesson_id = _create_published_lesson(client, teacher_token)

    ten_options = [{"text": f"Option {idx}", "is_correct": idx == 4, "order": idx} for idx in range(10)]
    response = client.post(
        f"/lessons/{lesson_id}/quizzes",
        json={
            "question": "Choose one",
            "order": 0,
            "options": ten_options,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 201
    assert len(response.json()["options"]) == 10

    eleven_options = [{"text": f"Option {idx}", "is_correct": idx == 4, "order": idx} for idx in range(11)]
    too_many = client.post(
        f"/lessons/{lesson_id}/quizzes",
        json={
            "question": "Too many",
            "order": 1,
            "options": eleven_options,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert too_many.status_code == 422


def test_quiz_requires_at_least_one_correct_option(client) -> None:
    _register(client, "teacher_quiz_no_correct@example.com", "teacher")
    teacher_token = _login(client, "teacher_quiz_no_correct@example.com")
    lesson_id = _create_published_lesson(client, teacher_token)

    response = client.post(
        f"/lessons/{lesson_id}/quizzes",
        json={
            "question": "No correct option",
            "order": 0,
            "options": [
                {"text": "A", "is_correct": False, "order": 0},
                {"text": "B", "is_correct": False, "order": 1},
            ],
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 422


def test_quiz_wrong_and_correct_answers_are_checked(client) -> None:
    _register(client, "teacher_quiz_check@example.com", "teacher")
    _register(client, "student_quiz_check@example.com", "student")

    teacher_token = _login(client, "teacher_quiz_check@example.com")
    student_token = _login(client, "student_quiz_check@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)

    client.post(
        f"/lessons/{lesson_id}/steps",
        json={"title": "S1", "block_type": "text", "content": "One", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    quiz = _create_quiz(client, teacher_token, lesson_id)
    wrong_option_id = next(option["id"] for option in quiz["options"] if not option["is_correct"])
    correct_option_id = next(option["id"] for option in quiz["options"] if option["is_correct"])

    client.post(f"/lessons/{lesson_id}/start", headers={"Authorization": f"Bearer {student_token}"})

    wrong = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": wrong_option_id},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert wrong.status_code == 200
    assert wrong.json()["correct"] is False
    assert wrong.json()["attempt_number"] == 1
    assert wrong.json()["passed"] is False

    correct = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": correct_option_id},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert correct.status_code == 200
    assert correct.json()["correct"] is True
    assert correct.json()["attempt_number"] == 2
    assert correct.json()["passed"] is True


def test_quiz_attempts_hints_and_progress_binding(client) -> None:
    _register(client, "teacher_quiz_progress@example.com", "teacher")
    _register(client, "student_quiz_progress@example.com", "student")

    teacher_token = _login(client, "teacher_quiz_progress@example.com")
    student_token = _login(client, "student_quiz_progress@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)

    client.post(
        f"/lessons/{lesson_id}/steps",
        json={"title": "S1", "block_type": "text", "content": "One", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    quiz = _create_quiz(client, teacher_token, lesson_id, hint="Подумай про сложение")
    wrong_option_id = next(option["id"] for option in quiz["options"] if not option["is_correct"])
    correct_option_id = next(option["id"] for option in quiz["options"] if option["is_correct"])

    client.post(f"/lessons/{lesson_id}/start", headers={"Authorization": f"Bearer {student_token}"})
    reached_last_step = client.post(f"/lessons/{lesson_id}/next", headers={"Authorization": f"Bearer {student_token}"})
    assert reached_last_step.status_code == 200
    assert reached_last_step.json()["status"] == "in_progress"
    assert reached_last_step.json()["completed_steps_count"] == 1
    assert reached_last_step.json()["completed_quizzes_count"] == 0

    first_wrong = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": wrong_option_id},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert first_wrong.status_code == 200
    assert first_wrong.json()["hint"] is None

    second_wrong = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": wrong_option_id},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert second_wrong.status_code == 200
    assert second_wrong.json()["hint"] == "Подумай про сложение"

    still_in_progress = client.get(f"/lessons/{lesson_id}/learn", headers={"Authorization": f"Bearer {student_token}"})
    assert still_in_progress.status_code == 200
    assert still_in_progress.json()["status"] == "in_progress"

    final = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": correct_option_id},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert final.status_code == 200
    assert final.json()["lesson_progress"]["completed"] is True
    assert final.json()["lesson_progress"]["completed_quizzes_count"] == 1

    completed = client.get(f"/lessons/{lesson_id}/learn", headers={"Authorization": f"Bearer {student_token}"})
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["completed_steps_count"] == 1
    assert completed.json()["completed_quizzes_count"] == 1


def test_quiz_multiple_correct_answers_exact_set_matching(client) -> None:
    _register(client, "teacher_quiz_multi@example.com", "teacher")
    _register(client, "student_quiz_multi@example.com", "student")

    teacher_token = _login(client, "teacher_quiz_multi@example.com")
    student_token = _login(client, "student_quiz_multi@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)
    client.post(
        f"/lessons/{lesson_id}/steps",
        json={"title": "S1", "block_type": "text", "content": "One", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    quiz_response = client.post(
        f"/lessons/{lesson_id}/quizzes",
        json={
            "question": "Choose prime numbers",
            "order": 0,
            "options": [
                {"text": "2", "is_correct": True, "order": 0},
                {"text": "3", "is_correct": True, "order": 1},
                {"text": "4", "is_correct": False, "order": 2},
            ],
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert quiz_response.status_code == 201
    quiz = quiz_response.json()

    correct_ids = [item["id"] for item in quiz["options"] if item["is_correct"]]
    wrong_id = next(item["id"] for item in quiz["options"] if not item["is_correct"])

    client.post(f"/lessons/{lesson_id}/start", headers={"Authorization": f"Bearer {student_token}"})
    client.post(f"/lessons/{lesson_id}/next", headers={"Authorization": f"Bearer {student_token}"})

    incomplete = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_ids": [correct_ids[0]]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert incomplete.status_code == 200
    assert incomplete.json()["correct"] is False

    extra = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_ids": [*correct_ids, wrong_id]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert extra.status_code == 200
    assert extra.json()["correct"] is False

    exact = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_ids": correct_ids},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert exact.status_code == 200
    assert exact.json()["correct"] is True
