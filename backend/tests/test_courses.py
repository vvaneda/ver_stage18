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


def test_teacher_can_create_course_module_lesson(client) -> None:
    _register(client, "teacher_courses@example.com", "teacher")
    teacher_token = _login(client, "teacher_courses@example.com")

    course = client.post(
        "/courses",
        json={
            "title": "Scratch Basics",
            "description": "Intro course",
            "status": "draft",
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert course.status_code == 201
    course_id = course.json()["id"]

    module = client.post(
        f"/courses/{course_id}/modules",
        json={
            "title": "Module 1",
            "description": "First module",
            "order": 1,
            "status": "draft",
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert module.status_code == 201
    module_id = module.json()["id"]

    lesson = client.post(
        f"/courses/{course_id}/modules/{module_id}/lessons",
        json={
            "title": "Lesson A",
            "description": "First lesson",
            "order": 2,
            "status": "draft",
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    assert lesson.status_code == 201
    body = lesson.json()
    assert body["title"] == "Lesson A"
    assert body["order"] == 2


def test_course_structure_sorted_by_order(client) -> None:
    _register(client, "teacher_sorted@example.com", "teacher")
    teacher_token = _login(client, "teacher_sorted@example.com")

    course = client.post(
        "/courses",
        json={"title": "Sorting", "description": None, "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    module_b = client.post(
        f"/courses/{course['id']}/modules",
        json={"title": "Module B", "order": 2, "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()
    module_a = client.post(
        f"/courses/{course['id']}/modules",
        json={"title": "Module A", "order": 1, "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    client.post(
        f"/courses/{course['id']}/modules/{module_a['id']}/lessons",
        json={"title": "Lesson 2", "order": 2, "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    client.post(
        f"/courses/{course['id']}/modules/{module_a['id']}/lessons",
        json={"title": "Lesson 1", "order": 1, "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    structure = client.get(
        f"/courses/{course['id']}",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    assert structure.status_code == 200
    data = structure.json()
    assert [item["title"] for item in data["modules"]] == ["Module A", "Module B"]
    assert [item["title"] for item in data["modules"][0]["lessons"]] == ["Lesson 1", "Lesson 2"]


def test_student_sees_only_published_content(client) -> None:
    _register(client, "teacher_visibility@example.com", "teacher")
    _register(client, "student_visibility@example.com", "student")

    teacher_token = _login(client, "teacher_visibility@example.com")
    student_token = _login(client, "student_visibility@example.com")

    draft_course = client.post(
        "/courses",
        json={"title": "Draft Course", "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    published_course = client.post(
        "/courses",
        json={"title": "Published Course", "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    draft_module = client.post(
        f"/courses/{published_course['id']}/modules",
        json={"title": "Draft Module", "order": 1, "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()
    published_module = client.post(
        f"/courses/{published_course['id']}/modules",
        json={"title": "Published Module", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    client.post(
        f"/courses/{published_course['id']}/modules/{published_module['id']}/lessons",
        json={"title": "Draft Lesson", "order": 1, "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    client.post(
        f"/courses/{published_course['id']}/modules/{published_module['id']}/lessons",
        json={"title": "Published Lesson", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    client.post(
        f"/courses/{published_course['id']}/modules/{draft_module['id']}/lessons",
        json={"title": "Hidden Lesson", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    list_response = client.get(
        "/courses",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert list_response.status_code == 200
    listed_titles = [item["title"] for item in list_response.json()]
    assert listed_titles == ["Published Course"]

    draft_access = client.get(
        f"/courses/{draft_course['id']}",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert draft_access.status_code == 404

    published_access = client.get(
        f"/courses/{published_course['id']}",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert published_access.status_code == 200
    structure = published_access.json()

    assert [module["title"] for module in structure["modules"]] == ["Published Module"]
    assert [lesson["title"] for lesson in structure["modules"][0]["lessons"]] == ["Published Lesson"]


def test_teacher_can_update_and_delete_module_and_lesson(client) -> None:
    _register(client, "teacher_manage@example.com", "teacher")
    teacher_token = _login(client, "teacher_manage@example.com")

    course = client.post(
        "/courses",
        json={"title": "Manage Course", "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    module = client.post(
        f"/courses/{course['id']}/modules",
        json={"title": "Draft Module", "order": 5, "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    lesson = client.post(
        f"/courses/{course['id']}/modules/{module['id']}/lessons",
        json={"title": "Draft Lesson", "order": 9, "status": "draft"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    updated_module = client.patch(
        f"/courses/{course['id']}/modules/{module['id']}",
        json={"title": "Published Module", "order": 1, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert updated_module.status_code == 200
    assert updated_module.json()["title"] == "Published Module"
    assert updated_module.json()["status"] == "published"
    assert updated_module.json()["order"] == 1

    updated_lesson = client.patch(
        f"/courses/{course['id']}/modules/{module['id']}/lessons/{lesson['id']}",
        json={"title": "Published Lesson", "order": 2, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert updated_lesson.status_code == 200
    assert updated_lesson.json()["title"] == "Published Lesson"
    assert updated_lesson.json()["status"] == "published"
    assert updated_lesson.json()["order"] == 2

    delete_lesson_response = client.delete(
        f"/courses/{course['id']}/modules/{module['id']}/lessons/{lesson['id']}",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert delete_lesson_response.status_code == 204

    structure_after_lesson_delete = client.get(
        f"/courses/{course['id']}",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert structure_after_lesson_delete.status_code == 200
    assert structure_after_lesson_delete.json()["modules"][0]["lessons"] == []

    delete_module_response = client.delete(
        f"/courses/{course['id']}/modules/{module['id']}",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert delete_module_response.status_code == 204

    structure_after_module_delete = client.get(
        f"/courses/{course['id']}",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert structure_after_module_delete.status_code == 200
    assert structure_after_module_delete.json()["modules"] == []
