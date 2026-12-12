"""WebSocket notification channel (Fresco KitchenOS)."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any

import aiohttp

from .auth import CognitoSession
from .exceptions import InstantPotAuthError
from .models import InstantPotStatus, parse_status

_LOGGER = logging.getLogger(__name__)

WS_URL = "wss://notifications.fresco-kitchenos.com/"
MAX_BACKOFF = 60


class NotificationsSession:
    """Keep the socket open and report each status update."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        cognito: CognitoSession,
        on_status: Callable[[InstantPotStatus], None],
        on_auth_error: Callable[[], None],
    ) -> None:
        self._session = session
        self._cognito = cognito
        self._on_status = on_status
        self._on_auth_error = on_auth_error
        self._task: asyncio.Task[None] | None = None
        self._backoff = 1

    def start(self, create_task: Callable[..., Any]) -> None:
        """Start listening in a background task."""
        self._task = create_task(self._run(), "instantpot_notifications")

    async def stop(self) -> None:
        """Stop listening."""
        if not self._task:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None

    async def _run(self) -> None:
        while True:
            try:
                await self._pump()
            except InstantPotAuthError:
                self._on_auth_error()
                return
            except Exception as err:  # noqa: BLE001 - keep reconnecting
                # The URL carries the token, so never log the message or traceback.
                _LOGGER.warning(
                    "Notification connection failed: %s %s",
                    type(err).__name__,
                    getattr(err, "status", ""),
                )
            await asyncio.sleep(self._backoff)
            self._backoff = min(self._backoff * 2, MAX_BACKOFF)

    async def _pump(self) -> None:
        id_token, _ = await self._cognito.tokens()
        async with self._session.ws_connect(
            WS_URL,
            params={"idToken": id_token},
            headers={"Origin": "https://app.fresco-kitchenos.com"},
            heartbeat=30,
        ) as ws:
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    self._handle(msg.data)

    def _handle(self, raw: str) -> None:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict) or not payload.get("device_id"):
            return
        self._backoff = 1
        self._on_status(parse_status(payload))
