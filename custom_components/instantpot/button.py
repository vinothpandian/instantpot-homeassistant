"""Cancel button."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import InstantPotConfigEntry
from .entity import InstantPotEntity
from .instantpot_client import InstantPotError


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InstantPotConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        InstantPotCancelButton(coordinator, cooker, "cancel")
        for cooker in coordinator.devices
    )


class InstantPotCancelButton(InstantPotEntity, ButtonEntity):
    _attr_icon = "mdi:stop-circle-outline"

    async def async_press(self) -> None:
        try:
            await self.coordinator.client.cancel(self._cooker_id)
        except InstantPotError as err:
            raise HomeAssistantError(str(err)) from err
