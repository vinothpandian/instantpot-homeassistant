"""Config flow tests."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.data_entry_flow import FlowResultType

from custom_components.instantpot.const import DOMAIN
from custom_components.instantpot.instantpot_client import (
    DeviceInfo,
    InstantPotAuthError,
    InstantPotConnectionError,
)

CLIENT = "custom_components.instantpot.config_flow.InstantPotClient"
INPUT = {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"}


async def _submit(hass, login_error=None):
    with (
        patch(f"{CLIENT}.login", side_effect=login_error),
        patch(f"{CLIENT}.list_devices", return_value=[DeviceInfo("a", "Pot")]),
        patch("custom_components.instantpot.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
        return await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)


async def test_success(hass):
    result = await _submit(hass)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == INPUT


@pytest.mark.parametrize(
    ("error", "key"),
    [
        (InstantPotAuthError("bad"), "invalid_auth"),
        (InstantPotConnectionError("down"), "cannot_connect"),
    ],
)
async def test_errors(hass, error, key):
    result = await _submit(hass, error)
    assert result["errors"] == {"base": key}


async def test_reauth(hass, config_entry):
    with (
        patch(f"{CLIENT}.login"),
        patch(f"{CLIENT}.list_devices", return_value=[]),
        patch("custom_components.instantpot.async_setup_entry", return_value=True),
    ):
        result = await config_entry.start_reauth_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_PASSWORD: "new"}
        )
        await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_PASSWORD] == "new"
