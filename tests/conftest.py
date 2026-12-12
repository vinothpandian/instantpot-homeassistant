"""Shared fixtures."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.instantpot.const import DOMAIN
from custom_components.instantpot.instantpot_client import DeviceInfo
from tests.fakes import FakeSession

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    return


@pytest.fixture
def session() -> FakeSession:
    return FakeSession()


@pytest.fixture
def config_entry(hass) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"},
        unique_id="user@example.com",
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def client():
    """Replace the cloud client used during setup."""
    mock = MagicMock()
    mock.login = AsyncMock()
    mock.cancel = AsyncMock()
    mock.close = AsyncMock()
    mock.list_devices = AsyncMock(
        return_value=[DeviceInfo("pot-device-001", "Kitchen Pot")]
    )
    with patch("custom_components.instantpot.InstantPotClient", return_value=mock):
        yield mock
