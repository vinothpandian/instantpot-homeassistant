# Instant Pot (Instant Connect) for Home Assistant

Custom integration that shows the live status of WiFi Instant Pot cookers on the Instant Connect cloud (for example the Pro Plus) and lets you cancel the running program.

> **Unofficial.** Not affiliated with or endorsed by Instant Brands. It uses the private API of the Instant Connect app, which can change or stop working at any time. Use it at your own risk, and never rely on it for safety: stay able to check and stop the cooker yourself.

## Install

### HACS

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/vinothpandian/instantpot-homeassistant` with type **Integration**.
2. Install **Instant Pot (Instant Connect)** and restart Home Assistant.

### Manual

Copy `custom_components/instantpot/` into the `custom_components/` folder of your Home Assistant config directory and restart.

## Set up

Pair the cooker in the Instant Connect app first. Then go to **Settings → Devices & services → Add integration → Instant Pot (Instant Connect)** and sign in with the same email and password. The password is stored in Home Assistant's configuration storage.

## Entities

| Entity | Description |
|--------|-------------|
| State | `idle`, `preheating`, `cooking`, `keep_warm`, `done` or `unknown` |
| Program | Active program, such as Pressure Cook |
| Time remaining | Time left, when reported |
| Target pressure | `low`, `high` or `max`, when reported |
| Cancel | Button that stops the running program |

## Action

```yaml
action: instantpot.cancel
data:
  device_id: "<cooker device>"
```

## Known limitations

- Cloud only; there is no local control.
- Starting a program and changing keep warm are not supported.
- Sensors stay unavailable until the cooker first reports after Home Assistant starts.
- If the connection to the cloud drops, sensors keep their last value until the next update.
- The state mapping is based on community reverse engineering and may not cover every model or program.
- Cookers added to the account later appear after reloading the integration.

## Development

Uses [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run pytest
uv run ruff check
```

## Credits

The cloud protocol was worked out by [seanlaidlaw/homeassistant-instantpot](https://github.com/seanlaidlaw/homeassistant-instantpot) and [Lenger34/ha-instant-pot](https://github.com/Lenger34/ha-instant-pot).

## License

[MIT](LICENSE)
