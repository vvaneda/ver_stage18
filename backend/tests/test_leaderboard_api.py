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


def _prepare_group_course_and_students(client, *, suffix: str, students_count: int = 3):
    teacher_email = f"teacher.leaderboard.{suffix}@example.com"
    _register(client, teacher_email, "teacher")
    teacher_token = _login(client, teacher_email)

    group = client.post(
        "/groups/teacher",
        json={"name": f"Group {suffix}"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    course = client.post(
        "/courses",
        json={"title": f"Course {suffix}", "status": "published"},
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
    client.post(
        f"/lessons/{lesson['id']}/steps",
        json={"title": "Step", "block_type": "text", "content": "content", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    quiz = client.post(
        f"/lessons/{lesson['id']}/quizzes",
        json={
            "question": "2+2",
            "order": 1,
            "options": [
                {"text": "4", "is_correct": True, "order": 0},
                {"text": "5", "is_correct": False, "order": 1},
            ],
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()
    correct_option_id = next(item["id"] for item in quiz["options"] if item["is_correct"])

    assign = client.patch(
        f"/groups/teacher/{group['id']}/assign-course",
        json={"course_id": course["id"]},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert assign.status_code == 200

    students: list[dict] = []
    for index in range(students_count):
        email = f"student.{suffix}.{index}@example.com"
        _register(client, email, "student")
        token = _login(client, email)
        joined = client.post(
            "/groups/join",
            json={"join_code": group["join_code"]},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert joined.status_code == 200
        students.append({"email": email, "token": token})

    return {
        "teacher_token": teacher_token,
        "group": group,
        "lesson": lesson,
        "correct_option_id": correct_option_id,
        "students": students,
    }


def _set_profile_name(client, *, token: str, full_name: str) -> None:
    response = client.patch(
        "/profile/me",
        json={"full_name": full_name, "student_grade": 3},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200


def _student_complete_lesson_flow(client, *, token: str, lesson_id: int, correct_option_id: int) -> None:
    assert client.post(f"/lessons/{lesson_id}/start", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.post(f"/lessons/{lesson_id}/next", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    quizzes = client.get(f"/lessons/{lesson_id}/quizzes", headers={"Authorization": f"Bearer {token}"}).json()
    quiz_id = quizzes[0]["id"]
    submit = client.post(
        f"/lessons/{lesson_id}/quizzes/{quiz_id}/submit",
        json={"selected_option_id": correct_option_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert submit.status_code == 200


def test_leaderboard_calculation_normalization_and_ranks(client):
    prepared = _prepare_group_course_and_students(client, suffix="calc", students_count=3)
    lesson_id = prepared["lesson"]["id"]
    correct_option_id = prepared["correct_option_id"]

    _student_complete_lesson_flow(
        client,
        token=prepared["students"][0]["token"],
        lesson_id=lesson_id,
        correct_option_id=correct_option_id,
    )
    assert client.post(
        f"/lessons/{lesson_id}/start",
        headers={"Authorization": f"Bearer {prepared['students'][1]['token']}"},
    ).status_code == 200
    assert client.post(
        f"/lessons/{lesson_id}/next",
        headers={"Authorization": f"Bearer {prepared['students'][1]['token']}"},
    ).status_code == 200

    response = client.get(
        f"/leaderboards/groups/{prepared['group']['id']}",
        headers={"Authorization": f"Bearer {prepared['teacher_token']}"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["participants_count"] == 3
    assert [item["rank"] for item in payload["entries"]] == [1, 2, 3]
    assert payload["entries"][0]["score"] >= payload["entries"][1]["score"] >= payload["entries"][2]["score"]
    for entry in payload["entries"]:
        assert 0 <= entry["score"] <= 1
        assert 0 <= entry["xp_norm"] <= 1
        assert 0 <= entry["progress_norm"] <= 1
        assert 0 <= entry["activity_norm"] <= 1
        assert "email" not in entry
        assert "full_name" not in entry


def test_leaderboard_uses_profile_full_name_if_present(client):
    prepared = _prepare_group_course_and_students(client, suffix="names", students_count=2)
    _set_profile_name(client, token=prepared["students"][0]["token"], full_name="Милена")

    response = client.get(
        f"/leaderboards/groups/{prepared['group']['id']}",
        headers={"Authorization": f"Bearer {prepared['teacher_token']}"},
    )
    assert response.status_code == 200
    entries = response.json()["entries"]
    names = {item["nickname"] for item in entries}
    assert "Милена" in names


def test_leaderboard_tie_break_by_user_id(client):
    prepared = _prepare_group_course_and_students(client, suffix="tie", students_count=2)

    response = client.get(
        f"/leaderboards/groups/{prepared['group']['id']}",
        headers={"Authorization": f"Bearer {prepared['teacher_token']}"},
    )
    assert response.status_code == 200
    entries = response.json()["entries"]
    assert len(entries) == 2
    assert entries[0]["score"] == entries[1]["score"]
    assert entries[0]["user_id"] < entries[1]["user_id"]
    assert [item["rank"] for item in entries] == [1, 2]


def test_leaderboard_group_isolation(client):
    prepared_a = _prepare_group_course_and_students(client, suffix="iso_a", students_count=1)
    prepared_b = _prepare_group_course_and_students(client, suffix="iso_b", students_count=1)

    response = client.get(
        f"/leaderboards/groups/{prepared_a['group']['id']}",
        headers={"Authorization": f"Bearer {prepared_a['teacher_token']}"},
    )
    assert response.status_code == 200
    entries = response.json()["entries"]
    assert len(entries) == 1
    response_b = client.get(
        f"/leaderboards/groups/{prepared_b['group']['id']}",
        headers={"Authorization": f"Bearer {prepared_b['teacher_token']}"},
    )
    assert response_b.status_code == 200
    user_ids_group_b = {item["user_id"] for item in response_b.json()["entries"]}
    assert entries[0]["user_id"] not in user_ids_group_b


def test_student_leaderboard_top_and_my_position(client):
    prepared = _prepare_group_course_and_students(client, suffix="student_view", students_count=2)
    lesson_id = prepared["lesson"]["id"]
    correct_option_id = prepared["correct_option_id"]
    me_token = prepared["students"][0]["token"]

    _student_complete_lesson_flow(
        client,
        token=me_token,
        lesson_id=lesson_id,
        correct_option_id=correct_option_id,
    )

    response = client.get(
        "/leaderboards/student/me?top=5",
        headers={"Authorization": f"Bearer {me_token}"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["group_id"] == prepared["group"]["id"]
    assert payload["top_limit"] == 5
    assert len(payload["top"]) <= 5
    assert payload["my_position"] is not None
    assert "email" not in payload["my_position"]


def test_leaderboard_updates_after_data_change(client):
    prepared = _prepare_group_course_and_students(client, suffix="update", students_count=1)
    lesson_id = prepared["lesson"]["id"]
    correct_option_id = prepared["correct_option_id"]
    student_token = prepared["students"][0]["token"]

    before = client.get(
        f"/leaderboards/groups/{prepared['group']['id']}",
        headers={"Authorization": f"Bearer {prepared['teacher_token']}"},
    )
    assert before.status_code == 200
    before_score = before.json()["entries"][0]["score"]

    _student_complete_lesson_flow(
        client,
        token=student_token,
        lesson_id=lesson_id,
        correct_option_id=correct_option_id,
    )

    after = client.get(
        f"/leaderboards/groups/{prepared['group']['id']}",
        headers={"Authorization": f"Bearer {prepared['teacher_token']}"},
    )
    assert after.status_code == 200
    after_score = after.json()["entries"][0]["score"]
    assert after_score >= before_score
