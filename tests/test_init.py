"""Setup, entity and action tests."""

from __future__ import annotations

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.instantpot.const import DOMAIN
from custom_components.instantpot.instantpot_client import (
    InstantPotAuthError,
    InstantPotConnectionError,
    parse_status,
)
from tests.fixture_loader import load_fixture_json


async def _setup(hass, config_entry):
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()


async def test_setup_update_and_unload(hass, config_entry, client):
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.kitchen_pot_state").state == "unavailable"

    on_status = client.start_notifications.call_args.args[0]
    on_status(parse_status(load_fixture_json("ws_cooking.json")))
    await hass.async_block_till_done()

    assert hass.states.get("sensor.kitchen_pot_state").state == "cooking"
    assert hass.states.get("sensor.kitchen_pot_program").state == "Pressure Cook"
    assert hass.states.get("sensor.kitchen_pot_target_pressure").state == "high"

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    client.close.assert_awaited_once()


async def test_cancel_button_and_action(hass, config_entry, client):
    await _setup(hass, config_entry)

    await hass.services.async_call(
        "button", "press", {"entity_id": "button.kitchen_pot_cancel"}, blocking=True
    )
    device_id = er.async_get(hass).async_get("button.kitchen_pot_cancel").device_id
    await hass.services.async_call(
        DOMAIN, "cancel", {"device_id": device_id}, blocking=True
    )
    assert client.cancel.await_count == 2
    client.cancel.assert_awaited_with("pot-device-001")

    client.cancel.side_effect = InstantPotConnectionError("down")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN, "cancel", {"device_id": device_id}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "cancel", {"device_id": "nope"}, blocking=True
        )


@pytest.mark.parametrize(
    ("error", "state"),
    [
        (InstantPotAuthError("bad"), ConfigEntryState.SETUP_ERROR),
        (InstantPotConnectionError("down"), ConfigEntryState.SETUP_RETRY),
    ],
)
async def test_setup_errors(hass, config_entry, client, error, state):
    client.login.side_effect = error
    await _setup(hass, config_entry)
    assert config_entry.state is state
