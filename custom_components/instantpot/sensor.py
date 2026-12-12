"""Status sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import InstantPotConfigEntry, InstantPotCoordinator
from .entity import InstantPotEntity
from .instantpot_client import CookState, DeviceInfo, InstantPotStatus


@dataclass(frozen=True, kw_only=True)
class InstantPotSensorDescription(SensorEntityDescription):
    value_fn: Callable[[InstantPotStatus], str | int | None]


SENSORS = (
    InstantPotSensorDescription(
        key="state",
        icon="mdi:pot-steam",
        device_class=SensorDeviceClass.ENUM,
        options=[state.value for state in CookState],
        value_fn=lambda status: status.state.value,
    ),
    InstantPotSensorDescription(
        key="program",
        value_fn=lambda status: status.program,
    ),
    InstantPotSensorDescription(
        key="time_remaining",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda status: status.time_remaining_seconds,
    ),
    InstantPotSensorDescription(
        key="pressure",
        value_fn=lambda status: status.target_pressure,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InstantPotConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        InstantPotSensor(coordinator, cooker, description)
        for cooker in coordinator.devices
        for description in SENSORS
    )


class InstantPotSensor(InstantPotEntity, SensorEntity):
    entity_description: InstantPotSensorDescription

    def __init__(
        self,
        coordinator: InstantPotCoordinator,
        cooker: DeviceInfo,
        description: InstantPotSensorDescription,
    ) -> None:
        super().__init__(coordinator, cooker, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        # Nothing is known until the first notification arrives.
        return super().available and self._cooker_id in self.coordinator.data

    @property
    def native_value(self) -> str | int | None:
        status = self.coordinator.data.get(self._cooker_id)
        return self.entity_description.value_fn(status) if status else None

    @property
    def extra_state_attributes(self) -> dict[str, str | None] | None:
        status = self.coordinator.data.get(self._cooker_id)
        if not status or self.entity_description.key != "state":
            return None
        return {
            "device_state": status.device_state,
            "capability_id": status.capability_id,
        }
