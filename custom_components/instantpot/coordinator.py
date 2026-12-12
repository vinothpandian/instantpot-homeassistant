"""Holds the latest status pushed for each cooker on an account."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN
from .instantpot_client import DeviceInfo, InstantPotClient, InstantPotStatus

_LOGGER = logging.getLogger(__name__)


class InstantPotCoordinator(DataUpdateCoordinator[dict[str, InstantPotStatus]]):
    """Push-based coordinator: there is no polling."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: InstantPotConfigEntry,
        client: InstantPotClient,
        devices: list[DeviceInfo],
    ) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN)
        self.client = client
        self.devices = devices
        self.data = {}

    @callback
    def async_start(self) -> None:
        """Start receiving notifications."""
        entry = self.config_entry

        def _create_task(coro, name):
            return entry.async_create_background_task(self.hass, coro, name)

        self.client.start_notifications(
            self._async_handle_status,
            lambda: entry.async_start_reauth(self.hass),
            _create_task,
        )

    @callback
    def _async_handle_status(self, status: InstantPotStatus) -> None:
        self.async_set_updated_data({**self.data, status.device_id: status})


type InstantPotConfigEntry = ConfigEntry[InstantPotCoordinator]
