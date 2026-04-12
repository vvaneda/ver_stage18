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


def _scratch_project(opcodes: list[str]) -> dict:
    blocks = {f"b{index}": {"opcode": opcode} for index, opcode in enumerate(opcodes)}
    return {
        "targets": [{"name": "Sprite1", "blocks": blocks}],
        "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "test"},
    }


def test_structural_check_pass_and_fail(client) -> None:
    _register(client, "teacher_structural@example.com", "teacher")
    _register(client, "student_structural@example.com", "student")
    teacher_token = _login(client, "teacher_structural@example.com")
    student_token = _login(client, "student_structural@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)
    step_id = _create_scratch_step(client, teacher_token, lesson_id, "scratch_structural")

    fail_response = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/check",
        json={"project_json": _scratch_project(["motion_movesteps"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert fail_response.status_code == 200
    fail_data = fail_response.json()
    assert fail_data["status"] == "checked"
    assert fail_data["result"] == "fail"
    assert fail_data["validation"]["passed"] is False
    assert len(fail_data["validation"]["errors"]) >= 1

    pass_response = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked", "motion_movesteps", "control_repeat"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert pass_response.status_code == 200
    pass_data = pass_response.json()
    assert pass_data["status"] == "checked"
    assert pass_data["result"] == "pass"
    assert pass_data["validation"]["passed"] is True

    latest = client.get(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/submission/latest",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert latest.status_code == 200
    latest_data = latest.json()
    assert latest_data["status"] == "checked"
    assert latest_data["result"] == "pass"


def test_creative_submission_flow(client) -> None:
    _register(client, "teacher_creative@example.com", "teacher")
    _register(client, "student_creative@example.com", "student")
    teacher_token = _login(client, "teacher_creative@example.com")
    student_token = _login(client, "student_creative@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)
    creative_step_id = _create_scratch_step(client, teacher_token, lesson_id, "scratch_creative")

    submit = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{creative_step_id}/submit",
        json={"project_json": _scratch_project(["event_whenflagclicked"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert submit.status_code == 200
    submit_data = submit.json()
    assert submit_data["status"] == "submitted"
    assert submit_data["result"] == "needs_review"

    wrong_action = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{creative_step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert wrong_action.status_code == 400


def test_attempt_history_and_teacher_review(client) -> None:
    _register(client, "teacher_review@example.com", "teacher")
    _register(client, "student_review@example.com", "student")
    teacher_token = _login(client, "teacher_review@example.com")
    student_token = _login(client, "student_review@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)
    step_id = _create_scratch_step(client, teacher_token, lesson_id, "scratch_creative")

    for _ in range(2):
        submit = client.post(
            f"/lessons/{lesson_id}/scratch-steps/{step_id}/submit",
            json={"project_json": _scratch_project(["event_whenflagclicked"])},
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert submit.status_code == 200

    history = client.get(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/submissions/history",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert history.status_code == 200
    history_data = history.json()
    assert len(history_data) == 2
    assert {item["attempt_number"] for item in history_data} == {1, 2}

    teacher_list = client.get(
        "/scratch-submissions?status=needs_review",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert teacher_list.status_code == 200
    list_data = teacher_list.json()
    assert len(list_data) >= 2
    target_submission_id = list_data[0]["id"]

    detail = client.get(
        f"/scratch-submissions/{target_submission_id}",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert detail.status_code == 200
    detail_data = detail.json()
    assert detail_data["task_id"] == step_id
    assert "Собери проект" in (detail_data["task_content"] or "")

    review = client.post(
        f"/scratch-submissions/{target_submission_id}/review",
        headers={"Authorization": f"Bearer {teacher_token}"},
        json={
            "result": "pass",
            "score": 95,
            "feedback": "Хорошая работа, молодец!",
        },
    )
    assert review.status_code == 200
    review_data = review.json()
    assert review_data["status"] == "checked"
    assert review_data["result"] == "pass"
    assert review_data["score"] == 95

    teacher_history = client.get(
        f"/scratch-submissions/{target_submission_id}/history",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert teacher_history.status_code == 200
    teacher_history_data = teacher_history.json()
    assert len(teacher_history_data["attempts"]) == 2


def test_scratch_step_counts_in_progress_only_after_pass(client) -> None:
    _register(client, "teacher_progress_gate@example.com", "teacher")
    _register(client, "student_progress_gate@example.com", "student")
    teacher_token = _login(client, "teacher_progress_gate@example.com")
    student_token = _login(client, "student_progress_gate@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)
    step_id = _create_scratch_step(client, teacher_token, lesson_id, "scratch_structural")

    started = client.post(
        f"/lessons/{lesson_id}/start",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert started.status_code == 200
    assert started.json()["completed_steps_count"] == 0

    # Failing check should not count the step when moving next.
    fail_check = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/check",
        json={"project_json": _scratch_project(["motion_movesteps"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert fail_check.status_code == 200
    assert fail_check.json()["result"] == "fail"

    next_after_fail = client.post(
        f"/lessons/{lesson_id}/next",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert next_after_fail.status_code == 200
    assert next_after_fail.json()["completed_steps_count"] == 0

    # Passing check should count the step on next.
    pass_check = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked", "motion_movesteps", "control_repeat"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert pass_check.status_code == 200
    assert pass_check.json()["result"] == "pass"

    next_after_pass = client.post(
        f"/lessons/{lesson_id}/next",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert next_after_pass.status_code == 200
    assert next_after_pass.json()["completed_steps_count"] == 1


def test_student_latest_submission_prefers_review_over_newer_draft(client) -> None:
    _register(client, "teacher_latest_view@example.com", "teacher")
    _register(client, "student_latest_view@example.com", "student")
    teacher_token = _login(client, "teacher_latest_view@example.com")
    student_token = _login(client, "student_latest_view@example.com")

    lesson_id = _create_published_lesson(client, teacher_token)
    step_id = _create_scratch_step(client, teacher_token, lesson_id, "scratch_creative")

    submitted = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/submit",
        json={"project_json": _scratch_project(["event_whenflagclicked"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert submitted.status_code == 200
    submission_id = submitted.json()["id"]

    reviewed = client.post(
        f"/scratch-submissions/{submission_id}/review",
        json={"result": "needs_review", "score": 60, "feedback": "Добавь больше блоков"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert reviewed.status_code == 200

    # Student saves draft after teacher review.
    draft = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/submission/draft",
        json={"project_json": _scratch_project(["event_whenflagclicked", "looks_say"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert draft.status_code == 200
    assert draft.json()["status"] == "draft"

    latest = client.get(
        f"/lessons/{lesson_id}/scratch-steps/{step_id}/submission/latest",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert latest.status_code == 200
    latest_data = latest.json()
    assert latest_data["status"] == "checked"
    assert latest_data["result"] == "needs_review"
    assert latest_data["score"] == 60
    assert "Добавь больше блоков" in (latest_data["feedback"] or "")
