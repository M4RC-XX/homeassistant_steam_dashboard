"""Diagnostics support for Steam Dashboard."""
from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import SteamDashboardConfigEntry
from .const import CONF_API_KEY

TO_REDACT = {CONF_API_KEY}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SteamDashboardConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry with secrets redacted."""
    coordinator = entry.runtime_data
    coordinator_data: dict[str, Any] | None = None
    if coordinator.data is not None:
        coordinator_data = asdict(coordinator.data)
        for ts_key in ("last_logoff", "time_created"):
            if coordinator_data.get(ts_key) is not None:
                coordinator_data[ts_key] = coordinator_data[ts_key].isoformat()

    return {
        "entry": {
            "entry_id": entry.entry_id,
            "version": entry.version,
            "minor_version": entry.minor_version,
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "update_interval_seconds": (
                coordinator.update_interval.total_seconds()
                if coordinator.update_interval
                else None
            ),
            "data": coordinator_data,
        },
    }
