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


def _prepare_group_with_course(client):
    _register(client, "teacher.analytics@example.com", "teacher")
    _register(client, "student.a@example.com", "student")
    _register(client, "student.b@example.com", "student")

    teacher_token = _login(client, "teacher.analytics@example.com")
    student_a_token = _login(client, "student.a@example.com")
    student_b_token = _login(client, "student.b@example.com")

    group = client.post(
        "/groups/teacher",
        json={"name": "4B"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    course = client.post(
        "/courses",
        json={"title": "Analytic Course", "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    module = client.post(
        f"/courses/{course['id']}/modules",
        json={"title": "M", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    lesson = client.post(
        f"/courses/{course['id']}/modules/{module['id']}/lessons",
        json={"title": "L", "order": 0, "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    step = client.post(
        f"/lessons/{lesson['id']}/steps",
        json={"title": "Step", "block_type": "text", "content": "c", "order": 0},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    quiz = client.post(
        f"/lessons/{lesson['id']}/quizzes",
        json={
            "question": "2+2",
            "order": 1,
            "hint": "count",
            "options": [
                {"text": "4", "is_correct": True, "order": 0},
                {"text": "5", "is_correct": False, "order": 1},
            ],
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    assign = client.patch(
        f"/groups/teacher/{group['id']}/assign-course",
        json={"course_id": course["id"]},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert assign.status_code == 200

    join_a = client.post("/groups/join", json={"join_code": group["join_code"]}, headers={"Authorization": f"Bearer {student_a_token}"})
    join_b = client.post("/groups/join", json={"join_code": group["join_code"]}, headers={"Authorization": f"Bearer {student_b_token}"})
    assert join_a.status_code == 200
    assert join_b.status_code == 200

    # Student A builds real events through existing flow
    assert client.post(f"/lessons/{lesson['id']}/start", headers={"Authorization": f"Bearer {student_a_token}"}).status_code == 200
    assert client.post(f"/lessons/{lesson['id']}/next", headers={"Authorization": f"Bearer {student_a_token}"}).status_code == 200

    wrong_option_id = quiz["options"][1]["id"]
    correct_option_id = quiz["options"][0]["id"]
    quiz_wrong = client.post(
        f"/lessons/{lesson['id']}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": wrong_option_id},
        headers={"Authorization": f"Bearer {student_a_token}"},
    )
    assert quiz_wrong.status_code == 200

    quiz_ok = client.post(
        f"/lessons/{lesson['id']}/quizzes/{quiz['id']}/submit",
        json={"selected_option_id": correct_option_id},
        headers={"Authorization": f"Bearer {student_a_token}"},
    )
    assert quiz_ok.status_code == 200

    return {
        "teacher_token": teacher_token,
        "student_a_token": student_a_token,
        "group": group,
    }


def test_teacher_group_analytics_dashboard(client):
    prepared = _prepare_group_with_course(client)

    response = client.get(
        f"/teacher-analytics/groups/{prepared['group']['id']}/engagement",
        headers={"Authorization": f"Bearer {prepared['teacher_token']}"},
    )
    assert response.status_code == 200
    payload = response.json()

    assert payload["group_id"] == prepared["group"]["id"]
    assert payload["students_count"] == 2
    assert "average_m_f" in payload
    assert len(payload["students"]) == 2
    assert {"m_f", "m_lin", "category", "risk_level"}.issubset(payload["students"][0].keys())


def test_teacher_student_analytics_card_and_access_control(client):
    prepared = _prepare_group_with_course(client)

    dashboard = client.get(
        f"/teacher-analytics/groups/{prepared['group']['id']}/engagement",
        headers={"Authorization": f"Bearer {prepared['teacher_token']}"},
    ).json()
    student_id = dashboard["students"][0]["student_id"]

    card = client.get(
        f"/teacher-analytics/groups/{prepared['group']['id']}/students/{student_id}",
        headers={"Authorization": f"Bearer {prepared['teacher_token']}"},
    )
    assert card.status_code == 200
    body = card.json()

    assert "components" in body
    assert {"b", "c", "e", "b1", "c2", "e3"}.issubset(body["components"].keys())
    assert "trend" in body
    assert "interpretation" in body

    forbidden = client.get(
        f"/teacher-analytics/groups/{prepared['group']['id']}/engagement",
        headers={"Authorization": f"Bearer {prepared['student_a_token']}"},
    )
    assert forbidden.status_code == 403
