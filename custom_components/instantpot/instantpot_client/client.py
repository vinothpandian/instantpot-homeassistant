"""Fresco KitchenOS cloud client (Instant Connect app backend)."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import aiohttp

from .auth import TIMEOUT, USER_AGENT, CognitoSession
from .exceptions import InstantPotConnectionError
from .models import DeviceInfo, InstantPotStatus
from .ws import NotificationsSession

BASE_API = "https://api.fresco-kitchenos.com"


class InstantPotClient:
    """Account-level access to Instant Connect cookers."""

    def __init__(
        self, session: aiohttp.ClientSession, *, username: str, password: str
    ) -> None:
        self._session = session
        self._cognito = CognitoSession(session, username=username, password=password)
        self._notifications: NotificationsSession | None = None

    async def login(self) -> None:
        """Sign in to the account."""
        await self._cognito.login()

    async def list_devices(self) -> list[DeviceInfo]:
        """Return the WiFi cookers paired with the account."""
        text = await self._request(
            "GET", "/user/", headers={"Accept": "application/x.default+json;version=2"}
        )
        try:
            profile = json.loads(text)
        except json.JSONDecodeError as err:
            raise InstantPotConnectionError("Invalid JSON from /user/") from err

        devices: list[DeviceInfo] = []
        for item in profile.get("devices") or []:
            device_id = item.get("device_id")
            if not device_id:
                continue
            appliance = item.get("appliance") or {}
            devices.append(
                DeviceInfo(
                    device_id=device_id,
                    name=appliance.get("name") or f"Instant Pot {device_id[:8]}",
                    model=appliance.get("id"),
                )
            )
        return devices

    async def cancel(self, device_id: str, *, module_idx: int = 0) -> None:
        """Cancel the active program."""
        await self._request(
            "POST",
            "/cooking/execute",
            json_body={
                "appliance_module_idx": module_idx,
                "device_id": device_id,
                "command": "kitchenos:Command:Cancel",
                "composite_capabilities": [],
            },
        )

    def start_notifications(
        self,
        on_status: Callable[[InstantPotStatus], None],
        on_auth_error: Callable[[], None],
        create_task: Callable[..., Any],
    ) -> None:
        """Listen for live status pushed by the cloud."""
        self._notifications = NotificationsSession(
            self._session, self._cognito, on_status, on_auth_error
        )
        self._notifications.start(create_task)

    async def close(self) -> None:
        """Stop the notification listener."""
        if self._notifications:
            await self._notifications.stop()
            self._notifications = None

    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> str:
        # The API expects the IdToken; the AccessToken is a fallback.
        for token in await self._cognito.tokens():
            try:
                async with self._session.request(
                    method,
                    f"{BASE_API}{path}",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "User-Agent": USER_AGENT,
                        **(headers or {}),
                    },
                    json=json_body,
                    timeout=TIMEOUT,
                ) as resp:
                    status = resp.status
                    text = await resp.text()
            except (aiohttp.ClientError, TimeoutError) as err:
                raise InstantPotConnectionError(f"{path} request failed") from err
            if status not in (401, 403):
                break
        if status >= 300:
            raise InstantPotConnectionError(f"{path} returned {status}")
        return text
