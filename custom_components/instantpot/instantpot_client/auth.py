"""Cognito authentication for Instant Connect."""

from __future__ import annotations

import json
from time import monotonic
from typing import Any

import aiohttp

from .exceptions import InstantPotAuthError, InstantPotConnectionError

# Public app client of the Instant Connect mobile app; it has no client secret.
CLIENT_ID = "5qucjsjb9i1ahnddonctmp9hba"
AUTH_URL = "https://cognito-idp.us-east-2.amazonaws.com/"
USER_AGENT = "Instantbrands/20749 CFNetwork/3826.600.41 Darwin/24.6.0"
TIMEOUT = aiohttp.ClientTimeout(total=30)

_CREDENTIAL_ERRORS = ("NotAuthorizedException", "UserNotFoundException")


class CognitoSession:
    """USER_PASSWORD_AUTH and REFRESH_TOKEN_AUTH against AWS Cognito."""

    def __init__(
        self, session: aiohttp.ClientSession, *, username: str, password: str
    ) -> None:
        self._session = session
        self._username = username
        self._password = password
        self._access_token: str | None = None
        self._id_token: str | None = None
        self._refresh_token: str | None = None
        self._expires_at = 0.0

    async def login(self) -> None:
        """Sign in with the account password."""
        await self._initiate_auth(
            "USER_PASSWORD_AUTH",
            {"USERNAME": self._username, "PASSWORD": self._password},
        )

    async def refresh_if_needed(self) -> None:
        """Renew the tokens shortly before they expire."""
        if self._access_token and monotonic() < self._expires_at - 90:
            return
        if self._refresh_token:
            try:
                await self._initiate_auth(
                    "REFRESH_TOKEN_AUTH", {"REFRESH_TOKEN": self._refresh_token}
                )
                return
            except InstantPotAuthError:
                pass
        await self.login()

    async def tokens(self) -> tuple[str, str]:
        """Return valid (id_token, access_token)."""
        await self.refresh_if_needed()
        if not self._id_token or not self._access_token:
            raise InstantPotAuthError("No token available")
        return self._id_token, self._access_token

    async def _initiate_auth(self, flow: str, parameters: dict[str, str]) -> None:
        headers = {
            "Content-Type": "application/x-amz-json-1.1",
            "X-Amz-Target": "AWSCognitoIdentityProviderService.InitiateAuth",
            "User-Agent": USER_AGENT,
        }
        body = {"ClientId": CLIENT_ID, "AuthFlow": flow, "AuthParameters": parameters}
        try:
            async with self._session.post(
                AUTH_URL, headers=headers, json=body, timeout=TIMEOUT
            ) as resp:
                status = resp.status
                text = await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise InstantPotConnectionError(
                "Could not reach the login service"
            ) from err

        try:
            data: dict[str, Any] = json.loads(text)
        except json.JSONDecodeError:
            data = {}

        if status != 200:
            error = str(data.get("__type", ""))
            if any(name in error for name in _CREDENTIAL_ERRORS):
                raise InstantPotAuthError("Invalid email or password")
            raise InstantPotConnectionError(f"Login service returned {status} {error}")

        result = data.get("AuthenticationResult")
        if not result:
            # For example an MFA or new-password challenge.
            raise InstantPotAuthError("Login did not return tokens")
        self._access_token = result.get("AccessToken")
        self._id_token = result.get("IdToken")
        self._refresh_token = result.get("RefreshToken") or self._refresh_token
        self._expires_at = monotonic() + int(result.get("ExpiresIn", 3600))
