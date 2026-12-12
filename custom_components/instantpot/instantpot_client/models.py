"""Domain models for cookers and their status."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class CookState(StrEnum):
    """Normalized cooker state."""

    IDLE = "idle"
    PREHEATING = "preheating"
    COOKING = "cooking"
    KEEP_WARM = "keep_warm"
    DONE = "done"
    UNKNOWN = "unknown"


@dataclass(slots=True, frozen=True)
class DeviceInfo:
    device_id: str
    name: str
    model: str | None = None


@dataclass(slots=True, frozen=True)
class InstantPotStatus:
    device_id: str
    state: CookState = CookState.UNKNOWN
    program: str | None = None
    time_remaining_seconds: int | None = None
    target_pressure: str | None = None
    device_state: str | None = None
    capability_id: str | None = None


def map_device_state(device_state: str | None, program: str | None) -> CookState:
    """Map notification fields to a CookState (community-derived mapping)."""
    text = (program or device_state or "").lower()
    if "keep" in text and "warm" in text:
        return CookState.KEEP_WARM
    if "preheat" in text or text == "heating" or text.endswith(":heating"):
        return CookState.PREHEATING
    if "cook" in text or "pressure" in text or "running" in text:
        return CookState.COOKING
    if "done" in text or "complete" in text or "finished" in text:
        return CookState.DONE
    if "ready" in text or "idle" in text or "standby" in text:
        return CookState.IDLE
    return CookState.UNKNOWN


def parse_status(payload: dict[str, Any]) -> InstantPotStatus:
    """Turn one notification payload into a status."""
    capability = payload.get("capability") or {}
    cap_state = capability.get("state") or {}
    program = cap_state.get("name") or cap_state.get("text")
    progress = cap_state.get("progress") or {}

    remaining = None
    for key in ("remaining_seconds", "time_remaining", "remaining"):
        value = progress.get(key)
        if isinstance(value, (int, float)):
            remaining = int(value)
            break

    pressure = None
    for setting in cap_state.get("settings") or []:
        if "pressure" in (setting.get("reference_setting_id") or "").lower():
            value = setting.get("value") or {}
            pressure = _pressure_label(
                value.get("reference_value_id") or value.get("value")
            )

    device_state = payload.get("state")
    return InstantPotStatus(
        device_id=payload["device_id"],
        state=map_device_state(device_state, program),
        program=program,
        time_remaining_seconds=remaining,
        target_pressure=pressure,
        device_state=device_state,
        capability_id=capability.get("reference_capability_id"),
    )


def _pressure_label(reference: Any) -> str | None:
    if not reference:
        return None
    text = str(reference).lower()
    for label in ("low", "max", "high"):
        if label in text:
            return label
    return str(reference)
