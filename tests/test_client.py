"""Client, parsing and notification tests."""

from __future__ import annotations

import pytest

from custom_components.instantpot.instantpot_client import (
    CookState,
    InstantPotAuthError,
    InstantPotClient,
    InstantPotConnectionError,
    parse_status,
)
from custom_components.instantpot.instantpot_client.models import map_device_state
from custom_components.instantpot.instantpot_client.ws import NotificationsSession
from tests.fixture_loader import load_fixture, load_fixture_json


def _client(session) -> InstantPotClient:
    return InstantPotClient(session, username="user@example.com", password="secret")


async def test_bad_credentials(session):
    session.queue(400, "cognito_login_failure.json")
    with pytest.raises(InstantPotAuthError):
        await _client(session).login()


async def test_login_outage_is_not_an_auth_error(session):
    session.queue(500)
    with pytest.raises(InstantPotConnectionError):
        await _client(session).login()


async def test_list_devices_uses_id_token(session):
    session.queue(200, "cognito_login_success.json")
    session.queue(200, "user_profile.json")
    client = _client(session)
    await client.login()

    devices = await client.list_devices()

    assert [d.device_id for d in devices] == ["pot-device-001"]
    assert session.calls[-1][2]["headers"]["Authorization"] == "Bearer mock-id-token"


async def test_cancel_falls_back_to_access_token(session):
    session.queue(200, "cognito_login_success.json")
    session.queue(401)
    session.queue(202)
    client = _client(session)
    await client.login()

    await client.cancel("pot-device-001")

    method, url, kwargs = session.calls[-1]
    assert (method, url.endswith("/cooking/execute")) == ("POST", True)
    assert kwargs["headers"]["Authorization"] == "Bearer mock-access-token"
    assert kwargs["json"] == {
        "appliance_module_idx": 0,
        "device_id": "pot-device-001",
        "command": "kitchenos:Command:Cancel",
        "composite_capabilities": [],
    }


async def test_cancel_failure_raises(session):
    session.queue(200, "cognito_login_success.json")
    session.queue(500)
    client = _client(session)
    await client.login()
    with pytest.raises(InstantPotConnectionError):
        await client.cancel("pot-device-001")


async def test_expired_tokens_are_refreshed(session):
    session.queue(200, "cognito_login_success.json")
    session.queue(200, "cognito_refresh_success.json")
    client = _client(session)
    await client.login()
    client._cognito._expires_at = 0

    assert await client._cognito.tokens() == ("mock-id-token-2", "mock-access-token-2")
    assert session.calls[-1][2]["json"]["AuthFlow"] == "REFRESH_TOKEN_AUTH"


def test_parse_status():
    status = parse_status(load_fixture_json("ws_cooking.json"))
    assert status.state is CookState.COOKING
    assert status.program == "Pressure Cook"
    assert status.time_remaining_seconds == 720
    assert status.target_pressure == "high"


def test_parse_status_keeps_zero_remaining():
    payload = {
        "device_id": "x",
        "capability": {"state": {"progress": {"remaining_seconds": 0}}},
    }
    assert parse_status(payload).time_remaining_seconds == 0


@pytest.mark.parametrize(
    ("device_state", "program", "expected"),
    [
        ("kitchenos:DeviceState:Ready", None, CookState.IDLE),
        (None, "Preheating", CookState.PREHEATING),
        (None, "Pressure Cook", CookState.COOKING),
        (None, "Keep Warm", CookState.KEEP_WARM),
        ("kitchenos:DeviceState:Done", None, CookState.DONE),
        (None, None, CookState.UNKNOWN),
    ],
)
def test_map_device_state(device_state, program, expected):
    assert map_device_state(device_state, program) is expected


def test_notifications_ignore_noise(session):
    received = []
    ws = NotificationsSession(session, None, received.append, lambda: None)
    for raw in ("not json", "[]", '{"message": "Forbidden"}'):
        ws._handle(raw)
    ws._handle(load_fixture("ws_cooking.json"))
    assert [s.device_id for s in received] == ["pot-device-001"]
