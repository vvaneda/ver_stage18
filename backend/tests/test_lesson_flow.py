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


def test_teacher_can_create_lesson_steps(client) -> None:
    _register(client, "teacher_steps@example.com", "teacher")
    teacher_token = _login(client, "teacher_steps@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)

    step_2 = client.post(
        f"/lessons/{lesson_id}/steps",
        json={
            "title": "Step Two",
            "block_type": "text",
            "content": "Second",
            "order": 2,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert step_2.status_code == 201

    step_1 = client.post(
        f"/lessons/{lesson_id}/steps",
        json={
            "title": "Step One",
            "block_type": "image",
            "content": "First",
            "media_url": "https://example.com/image.png",
            "order": 1,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert step_1.status_code == 201

    listed = client.get(
        f"/lessons/{lesson_id}/steps",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert listed.status_code == 200
    data = listed.json()
    assert [item["title"] for item in data] == ["Step One", "Step Two"]
    assert data[0]["block_type"] == "image"


def test_teacher_can_upload_lesson_step_image_from_device(client) -> None:
    _register(client, "teacher_upload_step_media@example.com", "teacher")
    teacher_token = _login(client, "teacher_upload_step_media@example.com")
    lesson_id = _create_published_lesson(client, teacher_token)

    upload = client.post(
        f"/lessons/{lesson_id}/steps/media",
        headers={"Authorization": f"Bearer {teacher_token}"},
        files={"file": ("cat.png", b"fakepngcontent", "image/png")},
    )
    assert upload.status_code == 200
    payload = upload.json()
    assert payload["url"].startswith("/media/lesson-media/")


def test_student_sequential_navigation_and_completion(client) -> None:
    _register(client, "teacher_flow@example.com", "teacher")
    _register(client, "student_flow@example.com", "student")

    teacher_token = _login(client, "teacher_flow@example.com")
    student_token = _login(client, "student_flow@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)

    client.post(
        f"/lessons/{lesson_id}/steps",
        json={"title": "S1", "block_type": "text", "content": "One", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    client.post(
        f"/lessons/{lesson_id}/steps",
        json={"title": "S2", "block_type": "video", "content": "Two", "order": 1},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    initial = client.get(
        f"/lessons/{lesson_id}/learn",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert initial.status_code == 200
    assert initial.json()["status"] == "not_started"
    assert initial.json()["current_step"] is None

    started = client.post(
        f"/lessons/{lesson_id}/start",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"
    assert started.json()["current_step_index"] == 0
    assert started.json()["completed_steps_count"] == 0

    after_start = client.get(
        f"/lessons/{lesson_id}/learn",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert after_start.status_code == 200
    assert after_start.json()["current_step"]["title"] == "S1"

    next_step = client.post(
        f"/lessons/{lesson_id}/next",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert next_step.status_code == 200
    assert next_step.json()["status"] == "in_progress"
    assert next_step.json()["current_step_index"] == 1
    assert next_step.json()["completed_steps_count"] == 1

    reopened = client.get(
        f"/lessons/{lesson_id}/learn",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "in_progress"
    assert reopened.json()["current_step"]["title"] == "S2"

    completed = client.post(
        f"/lessons/{lesson_id}/next",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["completed"] is True
    assert completed.json()["completed_steps_count"] == 2

    final_state = client.get(
        f"/lessons/{lesson_id}/learn",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert final_state.status_code == 200
    assert final_state.json()["status"] == "completed"
    assert final_state.json()["current_step"]["title"] == "S2"
    assert final_state.json()["completed_steps_count"] == 2


def test_student_can_navigate_after_completion_and_new_steps(client) -> None:
    _register(client, "teacher_nav@example.com", "teacher")
    _register(client, "student_nav@example.com", "student")

    teacher_token = _login(client, "teacher_nav@example.com")
    student_token = _login(client, "student_nav@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)

    client.post(
        f"/lessons/{lesson_id}/steps",
        json={"title": "S1", "block_type": "text", "content": "One", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    client.post(
        f"/lessons/{lesson_id}/steps",
        json={"title": "S2", "block_type": "text", "content": "Two", "order": 1},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    client.post(f"/lessons/{lesson_id}/start", headers={"Authorization": f"Bearer {student_token}"})
    client.post(f"/lessons/{lesson_id}/next", headers={"Authorization": f"Bearer {student_token}"})
    client.post(f"/lessons/{lesson_id}/next", headers={"Authorization": f"Bearer {student_token}"})

    before_new_step = client.get(f"/lessons/{lesson_id}/learn", headers={"Authorization": f"Bearer {student_token}"})
    assert before_new_step.status_code == 200
    assert before_new_step.json()["status"] == "completed"

    client.post(
        f"/lessons/{lesson_id}/steps",
        json={"title": "S3", "block_type": "text", "content": "Three", "order": 2},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    reopened = client.get(f"/lessons/{lesson_id}/learn", headers={"Authorization": f"Bearer {student_token}"})
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "in_progress"
    assert reopened.json()["completed_steps_count"] == 2
    assert reopened.json()["total_steps"] == 3

    go_to_first = client.post(
        f"/lessons/{lesson_id}/go-to",
        json={"step_index": 0},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert go_to_first.status_code == 200
    assert go_to_first.json()["current_step_index"] == 0

    go_previous = client.post(
        f"/lessons/{lesson_id}/previous",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert go_previous.status_code == 200
    assert go_previous.json()["current_step_index"] == 0

    client.post(f"/lessons/{lesson_id}/go-to", json={"step_index": 2}, headers={"Authorization": f"Bearer {student_token}"})
    final_next = client.post(f"/lessons/{lesson_id}/next", headers={"Authorization": f"Bearer {student_token}"})
    assert final_next.status_code == 200
    assert final_next.json()["status"] == "completed"
    assert final_next.json()["completed_steps_count"] == 3
