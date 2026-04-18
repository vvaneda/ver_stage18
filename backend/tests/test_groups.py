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


def _session_for_test_client(client):
    from app.db.session import get_db

    override = client.app.dependency_overrides[get_db]
    generator = override()
    session = next(generator)
    return session, generator


def test_teacher_creates_group_and_gets_join_code(client) -> None:
    _register(client, "teacher1@example.com", "teacher")
    token = _login(client, "teacher1@example.com")

    response = client.post(
        "/groups/teacher",
        json={"name": "4A"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "4A"
    assert isinstance(body["join_code"], str)
    assert len(body["join_code"]) == 8


def test_student_joins_group_with_valid_code(client) -> None:
    _register(client, "teacher2@example.com", "teacher")
    teacher_token = _login(client, "teacher2@example.com")

    created_group = client.post(
        "/groups/teacher",
        json={"name": "4B"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    _register(client, "student1@example.com", "student")
    student_token = _login(client, "student1@example.com")

    join_response = client.post(
        "/groups/join",
        json={"join_code": created_group["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )

    assert join_response.status_code == 200
    assert join_response.json()["id"] == created_group["id"]


def test_join_fails_with_invalid_code(client) -> None:
    _register(client, "student2@example.com", "student")
    student_token = _login(client, "student2@example.com")

    response = client.post(
        "/groups/join",
        json={"join_code": "INVALID1"},
        headers={"Authorization": f"Bearer {student_token}"},
    )

    assert response.status_code == 404


def test_teacher_sees_only_own_groups(client) -> None:
    _register(client, "teacher3@example.com", "teacher")
    _register(client, "teacher4@example.com", "teacher")

    token_1 = _login(client, "teacher3@example.com")
    token_2 = _login(client, "teacher4@example.com")

    client.post(
        "/groups/teacher",
        json={"name": "Group A"},
        headers={"Authorization": f"Bearer {token_1}"},
    )
    client.post(
        "/groups/teacher",
        json={"name": "Group B"},
        headers={"Authorization": f"Bearer {token_2}"},
    )

    groups_1 = client.get("/groups/teacher", headers={"Authorization": f"Bearer {token_1}"})
    assert groups_1.status_code == 200
    assert len(groups_1.json()) == 1
    assert groups_1.json()[0]["name"] == "Group A"


def test_student_membership_and_members_list(client) -> None:
    _register(client, "teacher5@example.com", "teacher")
    teacher_token = _login(client, "teacher5@example.com")

    group = client.post(
        "/groups/teacher",
        json={"name": "4C"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    _register(client, "student3@example.com", "student")
    student_token = _login(client, "student3@example.com")

    client.post(
        "/groups/join",
        json={"join_code": group["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )

    student_group = client.get("/groups/student", headers={"Authorization": f"Bearer {student_token}"})
    assert student_group.status_code == 200
    assert student_group.json()["group"]["id"] == group["id"]

    members = client.get(
        f"/groups/teacher/{group['id']}/members",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert members.status_code == 200
    assert len(members.json()["students"]) == 1
    assert members.json()["students"][0]["email"] == "student3@example.com"


def test_student_cannot_join_twice(client) -> None:
    _register(client, "teacher6@example.com", "teacher")
    teacher_token = _login(client, "teacher6@example.com")

    group_1 = client.post(
        "/groups/teacher",
        json={"name": "4D"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()
    group_2 = client.post(
        "/groups/teacher",
        json={"name": "4E"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    _register(client, "student4@example.com", "student")
    student_token = _login(client, "student4@example.com")

    first_join = client.post(
        "/groups/join",
        json={"join_code": group_1["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert first_join.status_code == 200

    second_join = client.post(
        "/groups/join",
        json={"join_code": group_2["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert second_join.status_code == 400


def test_teacher_access_tests(client) -> None:
    _register(client, "student5@example.com", "student")
    student_token = _login(client, "student5@example.com")

    response = client.post(
        "/groups/teacher",
        json={"name": "Should fail"},
        headers={"Authorization": f"Bearer {student_token}"},
    )

    assert response.status_code == 403


def test_teacher_can_assign_course_to_group(client) -> None:
    _register(client, "teacher_assign@example.com", "teacher")
    teacher_token = _login(client, "teacher_assign@example.com")

    group = client.post(
        "/groups/teacher",
        json={"name": "4F"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()
    course = client.post(
        "/courses",
        json={"title": "Assigned Course", "status": "published"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    assigned = client.patch(
        f"/groups/teacher/{group['id']}/assign-course",
        json={"course_id": course["id"]},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned_course_id"] == course["id"]
    assert assigned.json()["assigned_course_title"] == "Assigned Course"


def test_teacher_can_remove_student_from_group_with_cleanup(client) -> None:
    from sqlalchemy import select

    from app.models.badge import Badge, UserBadge
    from app.models.shop import UserItem
    from app.models.user import User

    _register(client, "teacher_remove_student@example.com", "teacher")
    _register(client, "student_remove_student@example.com", "student")

    teacher_token = _login(client, "teacher_remove_student@example.com")
    student_token = _login(client, "student_remove_student@example.com")

    group = client.post(
        "/groups/teacher",
        json={"name": "4G"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()
    join = client.post(
        "/groups/join",
        json={"join_code": group["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert join.status_code == 200

    session, generator = _session_for_test_client(client)
    student = session.scalar(select(User).where(User.email == "student_remove_student@example.com"))
    assert student is not None
    badge = Badge(code="cleanup_badge", title="Badge", description="desc", icon="⭐")
    session.add(badge)
    session.flush()
    session.add(UserBadge(user_id=student.id, badge_id=badge.id))
    session.add(UserItem(user_id=student.id, item_id=1, is_equipped=True))
    student.level = 3
    student.current_xp = 50
    student.xp_total = 250
    student_id = student.id
    session.add(student)
    session.commit()
    session.close()
    next(generator, None)

    removed = client.delete(
        f"/groups/teacher/{group['id']}/students/{student_id}",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert removed.status_code == 200

    members = client.get(
        f"/groups/teacher/{group['id']}/members",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert members.status_code == 200
    assert members.json()["students"] == []

    student_group = client.get("/groups/student", headers={"Authorization": f"Bearer {student_token}"})
    assert student_group.status_code == 200
    assert student_group.json()["group"] is None

    session, generator = _session_for_test_client(client)
    student = session.scalar(select(User).where(User.email == "student_remove_student@example.com"))
    assert student is not None
    assert student.group_id is None
    assert student.level == 1
    assert student.current_xp == 0
    assert student.xp_total == 0
    assert session.scalar(select(UserItem).where(UserItem.user_id == student.id)) is None
    assert session.scalar(select(UserBadge).where(UserBadge.user_id == student.id)) is None
    session.close()
    next(generator, None)


def test_teacher_can_delete_group_and_detach_students(client) -> None:
    from sqlalchemy import select

    from app.models.group import Group
    from app.models.user import User

    _register(client, "teacher_delete_group@example.com", "teacher")
    _register(client, "student_delete_group@example.com", "student")
    teacher_token = _login(client, "teacher_delete_group@example.com")
    student_token = _login(client, "student_delete_group@example.com")

    group = client.post(
        "/groups/teacher",
        json={"name": "4H"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()
    join = client.post(
        "/groups/join",
        json={"join_code": group["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert join.status_code == 200

    deleted = client.delete(
        f"/groups/teacher/{group['id']}",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert deleted.status_code == 200

    teacher_groups = client.get("/groups/teacher", headers={"Authorization": f"Bearer {teacher_token}"})
    assert teacher_groups.status_code == 200
    assert teacher_groups.json() == []

    student_group = client.get("/groups/student", headers={"Authorization": f"Bearer {student_token}"})
    assert student_group.status_code == 200
    assert student_group.json()["group"] is None

    session, generator = _session_for_test_client(client)
    group_row = session.scalar(select(Group).where(Group.id == group["id"]))
    student = session.scalar(select(User).where(User.email == "student_delete_group@example.com"))
    assert group_row is None
    assert student is not None
    assert student.group_id is None
    session.close()
    next(generator, None)
