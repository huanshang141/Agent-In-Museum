import pytest


@pytest.mark.asyncio
async def test_register_user_success(client):
    payload = {
        "username": "alice",
        "email": "alice@example.com",
        "password": "secret123",
    }

    response = await client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == payload["username"]
    assert body["email"] == payload["email"]
    assert "id" in body
    assert body["is_active"] is True
    assert body["is_superuser"] is False


@pytest.mark.asyncio
async def test_duplicate_username_rejected(client):
    first_payload = {
        "username": "bob",
        "email": "bob@example.com",
        "password": "secret123",
    }
    second_payload = {
        "username": "bob",
        "email": "bob2@example.com",
        "password": "secret123",
    }

    first = await client.post("/api/v1/auth/register", json=first_payload)
    duplicate = await client.post("/api/v1/auth/register", json=second_payload)

    assert first.status_code == 201
    assert duplicate.status_code == 400
    assert duplicate.json()["detail"] == "Username already registered"


@pytest.mark.asyncio
async def test_login_success_returns_token(client):
    register_payload = {
        "username": "charlie",
        "email": "charlie@example.com",
        "password": "secret123",
    }
    login_payload = {
        "username": "charlie",
        "password": "secret123",
    }

    register = await client.post("/api/v1/auth/register", json=register_payload)
    response = await client.post("/api/v1/auth/login", json=login_payload)

    assert register.status_code == 201
    assert response.status_code == 200
    body = response.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password_rejected(client):
    register_payload = {
        "username": "diana",
        "email": "diana@example.com",
        "password": "secret123",
    }
    wrong_login_payload = {
        "username": "diana",
        "password": "incorrect-password",
    }

    register = await client.post("/api/v1/auth/register", json=register_payload)
    response = await client.post("/api/v1/auth/login", json=wrong_login_payload)

    assert register.status_code == 201
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"
