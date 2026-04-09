def test_register_user(client) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": "student@example.com",
            "password": "strongpass123",
            "role": "student",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "student@example.com"
    assert body["role"] == "student"
    assert "password" not in body


def test_login_returns_token(client) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "teacher@example.com",
            "password": "strongpass123",
            "role": "teacher",
        },
    )

    response = client.post(
        "/auth/login",
        json={
            "email": "teacher@example.com",
            "password": "strongpass123",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str)
    assert body["user"]["role"] == "teacher"


def test_auth_me(client) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "admin@example.com",
            "password": "strongpass123",
            "role": "admin",
        },
    )

    login = client.post(
        "/auth/login",
        json={
            "email": "admin@example.com",
            "password": "strongpass123",
        },
    )
    token = login.json()["access_token"]

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "admin@example.com"
    assert body["role"] == "admin"


def test_protected_denies_without_token(client) -> None:
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_wrong_role_is_forbidden(client) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "student2@example.com",
            "password": "strongpass123",
            "role": "student",
        },
    )

    login = client.post(
        "/auth/login",
        json={
            "email": "student2@example.com",
            "password": "strongpass123",
        },
    )
    token = login.json()["access_token"]

    response = client.get(
        "/cabinet/admin",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
