"""Config flow."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import aiohttp_client

from .const import DOMAIN
from .instantpot_client import (
    DeviceInfo,
    InstantPotAuthError,
    InstantPotClient,
    InstantPotConnectionError,
)

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = vol.Schema(
    {vol.Required(CONF_USERNAME): str, vol.Required(CONF_PASSWORD): str}
)
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORD): str})


class InstantPotConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            username = user_input[CONF_USERNAME].strip()
            await self.async_set_unique_id(username.lower())
            self._abort_if_unique_id_configured()
            devices, errors = await self._validate(username, user_input[CONF_PASSWORD])
            if not errors:
                if not devices:
                    return self.async_abort(reason="no_devices")
                return self.async_create_entry(
                    title=username,
                    data={**user_input, CONF_USERNAME: username},
                )
        return self.async_show_form(
            step_id="user", data_schema=USER_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            _, errors = await self._validate(
                entry.data[CONF_USERNAME], user_input[CONF_PASSWORD]
            )
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=REAUTH_SCHEMA, errors=errors
        )

    async def _validate(
        self, username: str, password: str
    ) -> tuple[list[DeviceInfo], dict[str, str]]:
        client = InstantPotClient(
            aiohttp_client.async_get_clientsession(self.hass),
            username=username,
            password=password,
        )
        try:
            await client.login()
            return await client.list_devices(), {}
        except InstantPotAuthError:
            return [], {"base": "invalid_auth"}
        except InstantPotConnectionError:
            return [], {"base": "cannot_connect"}
        except Exception:
            _LOGGER.exception("Unexpected error while signing in")
            return [], {"base": "unknown"}
