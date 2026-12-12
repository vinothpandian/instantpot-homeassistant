"""Base entity."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import InstantPotCoordinator
from .instantpot_client import DeviceInfo as Cooker


class InstantPotEntity(CoordinatorEntity[InstantPotCoordinator]):
    """An entity belonging to one cooker."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: InstantPotCoordinator, cooker: Cooker, key: str
    ) -> None:
        super().__init__(coordinator)
        self._cooker_id = cooker.device_id
        self._attr_translation_key = key
        self._attr_unique_id = f"{cooker.device_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, cooker.device_id)},
            manufacturer="Instant Brands",
            model=cooker.model,
            name=cooker.name,
        )
