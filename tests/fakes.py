"""Minimal stand-in for an aiohttp session."""

from __future__ import annotations

from tests.fixture_loader import load_fixture


class FakeResponse:
    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self._body = body

    async def text(self) -> str:
        return self._body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> None:
        return None


class FakeSession:
    """Answers from queued responses and records each call."""

    def __init__(self) -> None:
        self.responses: list[tuple[int, str]] = []
        self.calls: list[tuple[str, str, dict]] = []

    def queue(self, status: int, fixture: str | None = None) -> None:
        self.responses.append((status, load_fixture(fixture) if fixture else ""))

    def request(self, method: str, url: str, **kwargs) -> FakeResponse:
        self.calls.append((method, url, kwargs))
        return FakeResponse(*self.responses.pop(0))

    def post(self, url: str, **kwargs) -> FakeResponse:
        return self.request("POST", url, **kwargs)
