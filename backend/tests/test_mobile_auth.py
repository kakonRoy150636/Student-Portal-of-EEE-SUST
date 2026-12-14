"""Mobile token auth tests: login, rotation, replay theft detection, logout."""

import pytest

from app.models.user import UserRole
from tests.conftest import make_user

pytestmark = pytest.mark.asyncio

PASSWORD = "Passw0rd!23"


async def test_mobile_login_refresh_rotation_and_logout(client, db):
    await make_user(db, role=UserRole.STUDENT, identifier="2023338099", password=PASSWORD)

    login = await client.post(
        "/api/v1/auth/mobile/login",
        json={"identifier": "2023338099", "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    body = login.json()
    assert body["user"]["identifier"] == "2023338099"
    first_refresh = body["tokens"]["refresh_token"]
    assert first_refresh
    assert "refresh_token" not in login.cookies

    refreshed = await client.post(
        "/api/v1/auth/mobile/refresh",
        json={"refresh_token": first_refresh},
    )
    assert refreshed.status_code == 200, refreshed.text
    second_refresh = refreshed.json()["tokens"]["refresh_token"]
    assert second_refresh != first_refresh

    # Replay of rotated token must revoke the whole family.
    replay = await client.post(
        "/api/v1/auth/mobile/refresh",
        json={"refresh_token": first_refresh},
    )
    assert replay.status_code == 401

    after_replay = await client.post(
        "/api/v1/auth/mobile/refresh",
        json={"refresh_token": second_refresh},
    )
    assert after_replay.status_code == 401

    # Fresh login + logout revokes token cleanly.
    login_again = await client.post(
        "/api/v1/auth/mobile/login",
        json={"identifier": "2023338099", "password": PASSWORD},
    )
    fresh_refresh = login_again.json()["tokens"]["refresh_token"]
    logout = await client.post(
        "/api/v1/auth/mobile/logout",
        json={"refresh_token": fresh_refresh},
    )
    assert logout.status_code == 200
    assert (
        await client.post("/api/v1/auth/mobile/refresh", json={"refresh_token": fresh_refresh})
    ).status_code == 401
