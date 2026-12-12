"""Instant Pot (Instant Connect) integration."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import aiohttp_client
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .const import ATTR_DEVICE_ID, DOMAIN, SERVICE_CANCEL
from .coordinator import InstantPotConfigEntry, InstantPotCoordinator
from .instantpot_client import (
    InstantPotAuthError,
    InstantPotClient,
    InstantPotError,
)

PLATFORMS = [Platform.BUTTON, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CANCEL_SCHEMA = vol.Schema({vol.Required(ATTR_DEVICE_ID): cv.string})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the integration-wide cancel action."""

    async def _cancel(call: ServiceCall) -> None:
        coordinator, cooker_id = _resolve_cooker(hass, call.data[ATTR_DEVICE_ID])
        try:
            await coordinator.client.cancel(cooker_id)
        except InstantPotError as err:
            raise HomeAssistantError(str(err)) from err

    hass.services.async_register(DOMAIN, SERVICE_CANCEL, _cancel, schema=CANCEL_SCHEMA)
    return True


def _resolve_cooker(
    hass: HomeAssistant, registry_id: str
) -> tuple[InstantPotCoordinator, str]:
    """Find the account and cloud id behind a Home Assistant device."""
    device = dr.async_get(hass).async_get(registry_id)
    if device:
        cooker_ids = {ident for domain, ident in device.identifiers if domain == DOMAIN}
        entry: ConfigEntry
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.state is not ConfigEntryState.LOADED:
                continue
            coordinator: InstantPotCoordinator = entry.runtime_data
            for cooker in coordinator.devices:
                if cooker.device_id in cooker_ids:
                    return coordinator, cooker.device_id
    raise ServiceValidationError(f"No loaded Instant Pot matches device {registry_id}")


async def async_setup_entry(hass: HomeAssistant, entry: InstantPotConfigEntry) -> bool:
    client = InstantPotClient(
        aiohttp_client.async_get_clientsession(hass),
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
    )
    try:
        await client.login()
        devices = await client.list_devices()
    except InstantPotAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except InstantPotError as err:
        raise ConfigEntryNotReady(str(err)) from err

    coordinator = InstantPotCoordinator(hass, entry, client, devices)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: InstantPotConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.client.close()
    return unload_ok
