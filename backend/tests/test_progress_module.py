def _register(client, email: str, role: str) -> None:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "strongpass123", "role": role},
    )
    assert response.status_code == 201


def _login(client, email: str) -> str:
    response = client.post(
        "/auth/login",
        json={"email": email, "password": "strongpass123"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def _create_course_with_two_lessons(client, teacher_token: str) -> tuple[int, int, int, int]:
    course = client.post(
        "/courses",
        json={"title": "Progress Course", "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    module = client.post(
        f"/courses/{course['id']}/modules",
        json={"title": "Module", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    lesson_1 = client.post(
        f"/courses/{course['id']}/modules/{module['id']}/lessons",
        json={"title": "Lesson 1", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    lesson_2 = client.post(
        f"/courses/{course['id']}/modules/{module['id']}/lessons",
        json={"title": "Lesson 2", "order": 1, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    return course["id"], module["id"], lesson_1["id"], lesson_2["id"]


def _add_one_step(client, teacher_token: str, lesson_id: int) -> None:
    response = client.post(
        f"/lessons/{lesson_id}/steps",
        json={"title": "Step", "block_type": "text", "content": "One", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 201


def _create_group(client, teacher_token: str, name: str = "4A") -> dict:
    response = client.post(
        "/groups/teacher",
        json={"name": name},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 201
    return response.json()


def _join_group(client, student_token: str, join_code: str) -> None:
    response = client.post(
        "/groups/join",
        json={"join_code": join_code},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert response.status_code == 200


def _assign_group_course(client, teacher_token: str, group_id: int, course_id: int) -> None:
    response = client.patch(
        f"/groups/teacher/{group_id}/assign-course",
        json={"course_id": course_id},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 200


def test_lesson_and_task_progress_percent_recalculation(client) -> None:
    _register(client, "teacher_progress_lesson@example.com", "teacher")
    _register(client, "student_progress_lesson@example.com", "student")

    teacher_token = _login(client, "teacher_progress_lesson@example.com")
    student_token = _login(client, "student_progress_lesson@example.com")

    course_id, module_id, lesson_id, _ = _create_course_with_two_lessons(client, teacher_token)

    for idx in range(2):
        client.post(
            f"/lessons/{lesson_id}/steps",
            json={"title": f"S{idx+1}", "block_type": "text", "content": "x", "order": idx},
            headers={"Authorization": f"Bearer {teacher_token}"},
        )

    quiz = client.post(
        f"/lessons/{lesson_id}/quizzes",
        json={
            "question": "1+1?",
            "order": 2,
            "options": [
                {"text": "1", "is_correct": False, "order": 0},
                {"text": "2", "is_correct": True, "order": 1},
            ],
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()
    wrong_option_id = quiz["options"][0]["id"]
    correct_option_id = quiz["options"][1]["id"]

    started = client.post(f"/lessons/{lesson_id}/start", headers={"Authorization": f"Bearer {student_token}"})
    assert started.status_code == 200
    assert started.json()["progress_percent"] == 0

    after_next = client.post(f"/lessons/{lesson_id}/next", headers={"Authorization": f"Bearer {student_token}"})
    assert after_next.status_code == 200
    assert after_next.json()["progress_percent"] == 25

    wrong = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": wrong_option_id},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert wrong.status_code == 200
    assert wrong.json()["lesson_progress"]["progress_percent"] == 25

    correct = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": correct_option_id},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert correct.status_code == 200
    assert correct.json()["lesson_progress"]["progress_percent"] == 75

    final_next = client.post(f"/lessons/{lesson_id}/next", headers={"Authorization": f"Bearer {student_token}"})
    assert final_next.status_code == 200
    assert final_next.json()["completed"] is True
    assert final_next.json()["progress_percent"] == 100


def test_course_progress_and_unlock_logic(client) -> None:
    _register(client, "teacher_progress_course_unlock@example.com", "teacher")
    _register(client, "student_progress_course_unlock@example.com", "student")

    teacher_token = _login(client, "teacher_progress_course_unlock@example.com")
    student_token = _login(client, "student_progress_course_unlock@example.com")

    course_id, module_id, lesson_1_id, lesson_2_id = _create_course_with_two_lessons(client, teacher_token)
    _add_one_step(client, teacher_token, lesson_1_id)
    _add_one_step(client, teacher_token, lesson_2_id)
    group = _create_group(client, teacher_token, "4P")
    _join_group(client, student_token, group["join_code"])
    _assign_group_course(client, teacher_token, group["id"], course_id)

    structure_initial = client.get(f"/courses/{course_id}", headers={"Authorization": f"Bearer {student_token}"})
    assert structure_initial.status_code == 200
    lessons = structure_initial.json()["modules"][0]["lessons"]
    assert lessons[0]["is_unlocked"] is True
    assert lessons[1]["is_unlocked"] is False
    assert structure_initial.json()["progress_percent"] == 0

    locked_open = client.get(f"/lessons/{lesson_2_id}/learn", headers={"Authorization": f"Bearer {student_token}"})
    assert locked_open.status_code == 403

    client.post(f"/lessons/{lesson_1_id}/start", headers={"Authorization": f"Bearer {student_token}"})
    client.post(f"/lessons/{lesson_1_id}/next", headers={"Authorization": f"Bearer {student_token}"})

    structure_after_first = client.get(f"/courses/{course_id}", headers={"Authorization": f"Bearer {student_token}"})
    assert structure_after_first.status_code == 200
    lessons_after_first = structure_after_first.json()["modules"][0]["lessons"]
    assert lessons_after_first[1]["is_unlocked"] is True
    assert structure_after_first.json()["completed_lessons_count"] == 1
    assert structure_after_first.json()["total_lessons_count"] == 2
    assert structure_after_first.json()["progress_percent"] == 50


def test_teacher_group_progress_summary(client) -> None:
    _register(client, "teacher_group_progress@example.com", "teacher")
    _register(client, "student_gp_1@example.com", "student")
    _register(client, "student_gp_2@example.com", "student")

    teacher_token = _login(client, "teacher_group_progress@example.com")
    student_1_token = _login(client, "student_gp_1@example.com")
    student_2_token = _login(client, "student_gp_2@example.com")

    group = _create_group(client, teacher_token, "4A")
    _join_group(client, student_1_token, group["join_code"])
    _join_group(client, student_2_token, group["join_code"])

    course_id, module_id, lesson_1_id, lesson_2_id = _create_course_with_two_lessons(client, teacher_token)
    _add_one_step(client, teacher_token, lesson_1_id)
    _add_one_step(client, teacher_token, lesson_2_id)
    _assign_group_course(client, teacher_token, group["id"], course_id)

    client.post(f"/lessons/{lesson_1_id}/start", headers={"Authorization": f"Bearer {student_1_token}"})
    client.post(f"/lessons/{lesson_1_id}/next", headers={"Authorization": f"Bearer {student_1_token}"})

    # trigger course progress calc for both students
    client.get(f"/courses/{course_id}", headers={"Authorization": f"Bearer {student_1_token}"})
    client.get(f"/courses/{course_id}", headers={"Authorization": f"Bearer {student_2_token}"})

    summary = client.get(
        f"/groups/teacher/{group['id']}/progress",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert summary.status_code == 200
    data = summary.json()
    assert data["students_count"] == 2

    by_email = {row["student_email"]: row for row in data["students"]}
    assert by_email["student_gp_1@example.com"]["average_progress_percent"] == 50
    assert by_email["student_gp_2@example.com"]["average_progress_percent"] == 0
    assert data["group_average_progress_percent"] == 25
