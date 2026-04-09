def _register_and_login(client, *, email: str, role: str) -> str:
    client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "strongpass123",
            "role": role,
        },
    )
    login_response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": "strongpass123",
        },
    )
    return login_response.json()["access_token"]


def test_get_profile(client) -> None:
    token = _register_and_login(client, email="student_profile@example.com", role="student")

    response = client.get(
        "/profile/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "student_profile@example.com"
    assert body["role"] == "student"


def test_update_profile_student(client) -> None:
    token = _register_and_login(client, email="student_update@example.com", role="student")

    response = client.patch(
        "/profile/me",
        json={
            "full_name": "Student Name",
            "student_grade": 3,
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Student Name"
    assert body["student_grade"] == 3


def test_update_profile_teacher(client) -> None:
    token = _register_and_login(client, email="teacher_update@example.com", role="teacher")

    response = client.patch(
        "/profile/me",
        json={
            "full_name": "Teacher Name",
            "teacher_subject": "Informatics",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Teacher Name"
    assert body["teacher_subject"] == "Informatics"


def test_cabinet_access_forbidden_for_wrong_role(client) -> None:
    teacher_token = _register_and_login(client, email="teacher_role@example.com", role="teacher")

    response = client.get(
        "/cabinet/student",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )

    assert response.status_code == 403
