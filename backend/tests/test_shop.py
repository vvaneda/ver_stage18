from datetime import datetime

from sqlalchemy import select

from app.db.session import get_db
from app.models.shop import UserItem, XpTransaction, XpTransactionType
from app.models.user import User


def _register(client, email: str, role: str) -> None:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "strongpass123", "role": role},
    )
    assert response.status_code == 201


def _login(client, email: str) -> str:
    response = client.post("/auth/login", json={"email": email, "password": "strongpass123"})
    assert response.status_code == 200
    return response.json()["access_token"]


def _session_for_test_client(client):
    override = client.app.dependency_overrides[get_db]
    generator = override()
    session = next(generator)
    return session, generator


def _grant_direct_xp(client, email: str, xp: int) -> None:
    session, generator = _session_for_test_client(client)
    user = session.scalar(select(User).where(User.email == email))
    assert user is not None
    user.xp_total = xp
    user.level = 1
    user.current_xp = xp
    session.add(user)
    session.commit()
    session.close()
    next(generator, None)


def _create_published_lesson(client, teacher_token: str) -> tuple[int, int]:
    course = client.post(
        "/courses",
        json={"title": "Shop Course", "status": "published"},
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

    return int(course["id"]), int(lesson["id"])


def _create_group_and_join(client, teacher_token: str, student_token: str, course_id: int) -> None:
    group = client.post(
        "/groups/teacher",
        json={"name": "1A"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert group.status_code == 201
    group_data = group.json()

    joined = client.post(
        "/groups/join",
        json={"join_code": group_data["join_code"]},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert joined.status_code == 200

    assigned = client.patch(
        f"/groups/teacher/{group_data['id']}/assign-course",
        json={"course_id": course_id},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert assigned.status_code == 200


def _create_scratch_step(client, teacher_token: str, lesson_id: int) -> int:
    response = client.post(
        f"/lessons/{lesson_id}/steps",
        json={
            "title": "Scratch Task",
            "block_type": "scratch",
            "content": "<p>Собери проект</p>",
            "scratch_task_type": "scratch_structural",
            "scratch_rules": {
                "required_blocks": ["motion_movesteps"],
                "required_events": ["event_whenflagclicked"],
                "require_loop": True,
            },
            "order": 0,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert response.status_code == 201
    return int(response.json()["id"])


def _scratch_project(opcodes: list[str]) -> dict:
    blocks = {f"b{index}": {"opcode": opcode} for index, opcode in enumerate(opcodes)}
    return {
        "targets": [{"name": "Sprite1", "blocks": blocks}],
        "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "test"},
    }


def _find_item_id(items: list[dict], code: str) -> int:
    for item in items:
        if item["code"] == code:
            return int(item["id"])
    raise AssertionError(f"Item code not found: {code}")


def test_shop_purchase_success_spends_xp_and_changes_level_progress(client) -> None:
    _register(client, "student_shop_success@example.com", "student")
    token = _login(client, "student_shop_success@example.com")
    _grant_direct_xp(client, "student_shop_success@example.com", 30)

    items_resp = client.get("/shop/items", headers={"Authorization": f"Bearer {token}"})
    assert items_resp.status_code == 200
    hat_id = _find_item_id(items_resp.json()["items"], "hat_starter_cap")

    purchase = client.post(
        "/shop/purchase",
        json={"item_id": hat_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert purchase.status_code == 200
    purchase_data = purchase.json()
    assert purchase_data["purchased"] is True
    assert purchase_data["wallet"]["earned_xp"] == 30
    assert purchase_data["wallet"]["spent_xp"] == 16
    assert purchase_data["wallet"]["available_xp"] == 14
    assert purchase_data["wallet"]["effective_xp"] == 14

    progress = client.get("/cabinet/student/progress", headers={"Authorization": f"Bearer {token}"})
    assert progress.status_code == 200
    progress_data = progress.json()
    assert progress_data["total_xp"] == 30
    assert progress_data["spent_xp"] == 16
    assert progress_data["available_xp"] == 14
    assert progress_data["effective_xp"] == 14
    assert progress_data["level"] == 1
    assert progress_data["current_level_xp"] == 14

    session, generator = _session_for_test_client(client)
    user = session.scalar(select(User).where(User.email == "student_shop_success@example.com"))
    assert user is not None
    spend_txs = list(
        session.scalars(
            select(XpTransaction).where(
                XpTransaction.user_id == user.id,
                XpTransaction.tx_type == XpTransactionType.SPEND,
            )
        ).all()
    )
    assert len(spend_txs) == 1
    assert spend_txs[0].amount_xp == 16
    session.close()
    next(generator, None)


def test_shop_has_ten_items_per_category(client) -> None:
    _register(client, "student_shop_catalog@example.com", "student")
    token = _login(client, "student_shop_catalog@example.com")
    items_resp = client.get("/shop/items", headers={"Authorization": f"Bearer {token}"})
    assert items_resp.status_code == 200
    items = items_resp.json()["items"]

    counts: dict[str, int] = {}
    for item in items:
        counts[item["category"]] = counts.get(item["category"], 0) + 1

    for category in ["background", "home_decor", "body_accessory", "neck_accessory", "face_accessory", "shoes", "hat"]:
        assert counts.get(category, 0) == 10


def test_shop_purchase_rejected_for_insufficient_xp(client) -> None:
    _register(client, "student_shop_lowxp@example.com", "student")
    token = _login(client, "student_shop_lowxp@example.com")

    items_resp = client.get("/shop/items", headers={"Authorization": f"Bearer {token}"})
    assert items_resp.status_code == 200
    expensive_id = _find_item_id(items_resp.json()["items"], "body_robot_armor")

    purchase = client.post(
        "/shop/purchase",
        json={"item_id": expensive_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert purchase.status_code == 400
    assert "Недостаточно XP" in purchase.json()["detail"]


def test_shop_purchase_is_idempotent_and_no_double_charge(client) -> None:
    _register(client, "student_shop_idempotent@example.com", "student")
    token = _login(client, "student_shop_idempotent@example.com")
    _grant_direct_xp(client, "student_shop_idempotent@example.com", 30)

    items_resp = client.get("/shop/items", headers={"Authorization": f"Bearer {token}"})
    hat_id = _find_item_id(items_resp.json()["items"], "hat_starter_cap")

    first = client.post("/shop/purchase", json={"item_id": hat_id}, headers={"Authorization": f"Bearer {token}"})
    second = client.post("/shop/purchase", json={"item_id": hat_id}, headers={"Authorization": f"Bearer {token}"})
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["purchased"] is True
    assert second.json()["purchased"] is False
    assert second.json()["wallet"]["spent_xp"] == 16
    assert second.json()["wallet"]["available_xp"] == 14

    session, generator = _session_for_test_client(client)
    user = session.scalar(select(User).where(User.email == "student_shop_idempotent@example.com"))
    assert user is not None
    spend_count = len(
        list(
            session.scalars(
                select(XpTransaction).where(
                    XpTransaction.user_id == user.id,
                    XpTransaction.tx_type == XpTransactionType.SPEND,
                )
            ).all()
        )
    )
    owned_count = len(list(session.scalars(select(UserItem).where(UserItem.user_id == user.id)).all()))
    assert spend_count == 1
    assert owned_count == 1
    session.close()
    next(generator, None)


def test_shop_purchase_rejected_for_missing_item(client) -> None:
    _register(client, "student_shop_missing@example.com", "student")
    token = _login(client, "student_shop_missing@example.com")
    _grant_direct_xp(client, "student_shop_missing@example.com", 100)

    purchase = client.post(
        "/shop/purchase",
        json={"item_id": 999999},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert purchase.status_code == 404


def test_level_up_resets_current_xp_variant_b(client) -> None:
    _register(client, "teacher_xp_reset@example.com", "teacher")
    _register(client, "student_xp_reset@example.com", "student")
    teacher_token = _login(client, "teacher_xp_reset@example.com")
    student_token = _login(client, "student_xp_reset@example.com")

    course_id, lesson_id = _create_published_lesson(client, teacher_token)
    _create_group_and_join(client, teacher_token, student_token, course_id)
    scratch_step_id = _create_scratch_step(client, teacher_token, lesson_id)

    checked = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{scratch_step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked", "motion_movesteps", "control_repeat"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert checked.status_code == 200

    progress = client.get("/cabinet/student/progress", headers={"Authorization": f"Bearer {student_token}"})
    assert progress.status_code == 200
    body = progress.json()
    assert body["level"] == 2
    assert body["total_xp"] == 100
    assert body["current_level_xp"] == 0
    assert body["available_xp"] == 0


def test_shop_purchase_fallback_by_code_when_item_id_stale(client) -> None:
    _register(client, "student_shop_code_fallback@example.com", "student")
    token = _login(client, "student_shop_code_fallback@example.com")
    _grant_direct_xp(client, "student_shop_code_fallback@example.com", 30)

    purchase = client.post(
        "/shop/purchase",
        json={"item_id": 999999, "item_code": "hat_starter_cap"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert purchase.status_code == 200
    body = purchase.json()
    assert body["purchased"] is True
    assert body["item"]["code"] == "hat_starter_cap"
    assert body["wallet"]["spent_xp"] == 16
    assert body["wallet"]["available_xp"] == 14


def test_shop_purchase_spends_current_xp_but_keeps_level(client) -> None:
    _register(client, "student_shop_keep_level@example.com", "student")
    token = _login(client, "student_shop_keep_level@example.com")

    session, generator = _session_for_test_client(client)
    user = session.scalar(select(User).where(User.email == "student_shop_keep_level@example.com"))
    assert user is not None
    user.level = 3
    user.current_xp = 80
    user.xp_total = 280
    session.add(user)
    session.commit()
    session.close()
    next(generator, None)

    items_resp = client.get("/shop/items", headers={"Authorization": f"Bearer {token}"})
    assert items_resp.status_code == 200
    item_id = _find_item_id(items_resp.json()["items"], "home_decor_sofa")

    purchase = client.post("/shop/purchase", json={"item_id": item_id}, headers={"Authorization": f"Bearer {token}"})
    assert purchase.status_code == 200
    assert purchase.json()["wallet"]["available_xp"] == 62

    progress = client.get("/cabinet/student/progress", headers={"Authorization": f"Bearer {token}"})
    assert progress.status_code == 200
    body = progress.json()
    assert body["level"] == 3
    assert body["available_xp"] == 62
    assert body["current_level_xp"] == 62


def test_shop_wear_flow_and_background_and_home_decor(client) -> None:
    _register(client, "student_shop_equip@example.com", "student")
    token = _login(client, "student_shop_equip@example.com")
    _grant_direct_xp(client, "student_shop_equip@example.com", 100)

    items_resp = client.get("/shop/items", headers={"Authorization": f"Bearer {token}"})
    items = items_resp.json()["items"]
    hat1 = _find_item_id(items, "hat_starter_cap")
    hat2 = _find_item_id(items, "hat_party_crown")
    bg = _find_item_id(items, "background_sunny_class")
    decor = _find_item_id(items, "home_decor_flowers")
    shoes = _find_item_id(items, "shoes_sneakers")
    unowned_face = _find_item_id(items, "face_coder_glasses")

    assert client.post("/shop/purchase", json={"item_id": hat1}, headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.post("/shop/purchase", json={"item_id": hat2}, headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.post("/shop/purchase", json={"item_id": bg}, headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.post("/shop/purchase", json={"item_id": decor}, headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.post("/shop/purchase", json={"item_id": shoes}, headers={"Authorization": f"Bearer {token}"}).status_code == 200

    first_equip = client.post("/shop/equip", json={"item_id": hat1}, headers={"Authorization": f"Bearer {token}"})
    second_equip = client.post("/shop/equip", json={"item_id": hat2}, headers={"Authorization": f"Bearer {token}"})
    bg_equip = client.post("/shop/equip", json={"item_id": bg}, headers={"Authorization": f"Bearer {token}"})
    decor_equip = client.post("/shop/equip", json={"item_id": decor}, headers={"Authorization": f"Bearer {token}"})
    shoes_equip = client.post("/shop/equip", json={"item_id": shoes}, headers={"Authorization": f"Bearer {token}"})
    hat_remove = client.post("/shop/equip", json={"item_id": hat2}, headers={"Authorization": f"Bearer {token}"})
    not_owned = client.post("/shop/equip", json={"item_id": unowned_face}, headers={"Authorization": f"Bearer {token}"})

    assert first_equip.status_code == 200
    assert second_equip.status_code == 200
    assert bg_equip.status_code == 200
    assert decor_equip.status_code == 200
    assert shoes_equip.status_code == 200
    assert hat_remove.status_code == 200
    assert hat_remove.json()["is_equipped"] is False
    assert not_owned.status_code == 400

    inventory = client.get("/shop/inventory", headers={"Authorization": f"Bearer {token}"})
    assert inventory.status_code == 200
    inv_items = inventory.json()["items"]
    hats = [item for item in inv_items if item["category"] == "hat"]
    assert len(hats) == 2
    assert sum(1 for item in hats if item["is_equipped"]) == 0
    assert any(item["item_id"] == bg and item["is_equipped"] for item in inv_items)
    assert any(item["item_id"] == decor and item["is_equipped"] for item in inv_items)
    assert any(item["item_id"] == shoes and item["is_equipped"] for item in inv_items)

    appearance = client.get("/shop/appearance", headers={"Authorization": f"Bearer {token}"})
    assert appearance.status_code == 200
    body = appearance.json()
    assert body["base_asset_key"] == "scratch_cat_body"
    assert body["background"] is not None
    assert body["background"]["item_id"] == bg
    assert body["hat"] is None
    assert body["home_decor"] is not None
    assert body["home_decor"]["item_id"] == decor
    assert body["shoes"] is not None
    assert body["shoes"]["item_id"] == shoes


def test_student_can_view_groupmate_avatar_appearance_only_within_group(client) -> None:
    _register(client, "teacher_avatar_view@example.com", "teacher")
    _register(client, "student_avatar_req@example.com", "student")
    _register(client, "student_avatar_target@example.com", "student")
    _register(client, "student_avatar_other@example.com", "student")

    teacher_token = _login(client, "teacher_avatar_view@example.com")
    requester_token = _login(client, "student_avatar_req@example.com")
    target_token = _login(client, "student_avatar_target@example.com")
    other_token = _login(client, "student_avatar_other@example.com")

    group_a = client.post(
        "/groups/teacher",
        json={"name": "A"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()
    group_b = client.post(
        "/groups/teacher",
        json={"name": "B"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    ).json()

    assert client.post(
        "/groups/join",
        json={"join_code": group_a["join_code"]},
        headers={"Authorization": f"Bearer {requester_token}"},
    ).status_code == 200
    target_join = client.post(
        "/groups/join",
        json={"join_code": group_a["join_code"]},
        headers={"Authorization": f"Bearer {target_token}"},
    )
    assert target_join.status_code == 200
    other_join = client.post(
        "/groups/join",
        json={"join_code": group_b["join_code"]},
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert other_join.status_code == 200

    _grant_direct_xp(client, "student_avatar_target@example.com", 100)
    items_resp = client.get("/shop/items", headers={"Authorization": f"Bearer {target_token}"})
    assert items_resp.status_code == 200
    hat_id = _find_item_id(items_resp.json()["items"], "hat_starter_cap")
    assert client.post(
        "/shop/purchase",
        json={"item_id": hat_id},
        headers={"Authorization": f"Bearer {target_token}"},
    ).status_code == 200
    assert client.post(
        "/shop/equip",
        json={"item_id": hat_id},
        headers={"Authorization": f"Bearer {target_token}"},
    ).status_code == 200

    session, generator = _session_for_test_client(client)
    target_user = session.scalar(select(User).where(User.email == "student_avatar_target@example.com"))
    other_user = session.scalar(select(User).where(User.email == "student_avatar_other@example.com"))
    assert target_user is not None
    assert other_user is not None
    session.close()
    next(generator, None)

    same_group = client.get(
        f"/shop/appearance/students/{target_user.id}",
        headers={"Authorization": f"Bearer {requester_token}"},
    )
    assert same_group.status_code == 200
    assert same_group.json()["hat"] is not None

    other_group = client.get(
        f"/shop/appearance/students/{other_user.id}",
        headers={"Authorization": f"Bearer {requester_token}"},
    )
    assert other_group.status_code == 404

def test_shop_regression_stage12_and_stage13_still_work_after_purchase(client) -> None:
    _register(client, "teacher_shop_regression@example.com", "teacher")
    _register(client, "student_shop_regression@example.com", "student")
    teacher_token = _login(client, "teacher_shop_regression@example.com")
    student_token = _login(client, "student_shop_regression@example.com")

    course_id, lesson_id = _create_published_lesson(client, teacher_token)
    _create_group_and_join(client, teacher_token, student_token, course_id)
    scratch_step_id = _create_scratch_step(client, teacher_token, lesson_id)

    checked = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{scratch_step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked", "motion_movesteps", "control_repeat"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert checked.status_code == 200
    assert checked.json()["result"] == "pass"

    before = client.get("/cabinet/student/progress", headers={"Authorization": f"Bearer {student_token}"})
    assert before.status_code == 200
    assert before.json()["level"] == 2
    assert before.json()["total_xp"] == 100
    assert before.json()["effective_xp"] == 0
    assert before.json()["current_level_xp"] == 0

    items_resp = client.get("/shop/items", headers={"Authorization": f"Bearer {student_token}"})
    hat_id = _find_item_id(items_resp.json()["items"], "hat_starter_cap")
    purchase = client.post("/shop/purchase", json={"item_id": hat_id}, headers={"Authorization": f"Bearer {student_token}"})
    assert purchase.status_code == 400
    assert "Недостаточно XP" in purchase.json()["detail"]

    after = client.get("/cabinet/student/progress", headers={"Authorization": f"Bearer {student_token}"})
    assert after.status_code == 200
    assert after.json()["total_xp"] == 100
    assert after.json()["spent_xp"] == 100
    assert after.json()["available_xp"] == 0
    assert after.json()["effective_xp"] == 0
    assert after.json()["level"] == 2

    streak = client.get("/achievements/student/streak", headers={"Authorization": f"Bearer {student_token}"})
    assert streak.status_code == 200
    assert streak.json()["current_streak"] >= 1

    session, generator = _session_for_test_client(client)
    user = session.scalar(select(User).where(User.email == "student_shop_regression@example.com"))
    assert user is not None
    user.last_activity_date = datetime.now().date()
    user.current_streak = 2
    user.longest_streak = 2
    session.add(user)
    session.commit()
    session.close()
    next(generator, None)

    # Проверяем, что активность следующего дня продолжает корректно обновлять streak.
    checked_again = client.post(
        f"/lessons/{lesson_id}/scratch-steps/{scratch_step_id}/check",
        json={"project_json": _scratch_project(["event_whenflagclicked", "motion_movesteps", "control_repeat"])},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert checked_again.status_code == 200
    streak_after = client.get("/achievements/student/streak", headers={"Authorization": f"Bearer {student_token}"})
    assert streak_after.status_code == 200
    assert streak_after.json()["current_streak"] >= 2
