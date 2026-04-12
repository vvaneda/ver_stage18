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

    return lesson["id"]


def _create_scratch_step(client, teacher_token: str, lesson_id: int, order: int = 0) -> int:
    response = client.post(
        f"/lessons/{lesson_id}/steps",
        json={
            "title": "Scratch Task",
            "block_type": "scratch",
            "content": "<p>Собери анимацию кота</p>",
            "order": order,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_student_can_save_scratch_project(client) -> None:
    _register(client, "teacher_scratch_save@example.com", "teacher")
    _register(client, "student_scratch_save@example.com", "student")

    teacher_token = _login(client, "teacher_scratch_save@example.com")
    student_token = _login(client, "student_scratch_save@example.com")
    lesson_id = _create_published_lesson(client, teacher_token)
    step_id = _create_scratch_step(client, teacher_token, lesson_id)

    payload = {
        "project_json": {
            "targets": [],
            "monitors": [],
            "extensions": [],
            "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "test"},
        }
    }
    response = client.put(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/project",
        json=payload,
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "saved"
    assert data["lesson_id"] == lesson_id
    assert data["lesson_step_id"] == step_id
    assert data["project_json"]["meta"]["agent"] == "test"
    assert data["updated_at"] is not None


def test_student_can_load_saved_scratch_project(client) -> None:
    _register(client, "teacher_scratch_load@example.com", "teacher")
    _register(client, "student_scratch_load@example.com", "student")

    teacher_token = _login(client, "teacher_scratch_load@example.com")
    student_token = _login(client, "student_scratch_load@example.com")
    lesson_id = _create_published_lesson(client, teacher_token)
    step_id = _create_scratch_step(client, teacher_token, lesson_id)

    save_response = client.put(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/project",
        json={
            "project_json": {
                "targets": [{"name": "Stage"}],
                "monitors": [],
                "extensions": [],
                "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "saved"},
            }
        },
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert save_response.status_code == 200

    loaded = client.get(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/project",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert loaded.status_code == 200
    data = loaded.json()
    assert data["source"] == "saved"
    assert data["project_json"]["targets"][0]["name"] == "Stage"
    assert data["project_json"]["meta"]["agent"] == "saved"


def test_returns_template_when_project_absent_and_validates_structure(client) -> None:
    _register(client, "teacher_scratch_template@example.com", "teacher")
    _register(client, "student_scratch_template@example.com", "student")

    teacher_token = _login(client, "teacher_scratch_template@example.com")
    student_token = _login(client, "student_scratch_template@example.com")
    lesson_id = _create_published_lesson(client, teacher_token)
    step_id = _create_scratch_step(client, teacher_token, lesson_id)

    template = client.get(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/project",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert template.status_code == 200
    template_data = template.json()
    assert template_data["source"] == "template"
    assert isinstance(template_data["project_json"]["targets"], list)
    assert isinstance(template_data["project_json"]["meta"], dict)

    invalid = client.put(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/project",
        json={"project_json": {"targets": "oops", "meta": []}},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert invalid.status_code == 422


def test_teacher_cannot_add_more_than_ten_scratch_steps(client) -> None:
    _register(client, "teacher_scratch_limit@example.com", "teacher")
    teacher_token = _login(client, "teacher_scratch_limit@example.com")
    lesson_id = _create_published_lesson(client, teacher_token)

    for index in range(10):
        step_id = _create_scratch_step(client, teacher_token, lesson_id, order=index)
        assert step_id > 0

    over_limit = client.post(
        f"/lessons/{lesson_id}/steps",
        json={
            "title": "Too much",
            "block_type": "scratch",
            "content": "<p>11th</p>",
            "order": 11,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert over_limit.status_code == 422
