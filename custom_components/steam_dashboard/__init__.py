"""The Steam Dashboard integration."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_API_KEY, CONF_STEAM_ID, DOMAIN
from .coordinator import SteamDashboardCoordinator

_LOGGER = logging.getLogger(__name__)

type SteamDashboardConfigEntry = ConfigEntry[SteamDashboardCoordinator]

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.IMAGE,
]


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate existing v1.0.x config entries smoothly without data loss."""
    _LOGGER.debug(
        "Checking Steam Dashboard config entry migration from %s.%s",
        config_entry.version,
        config_entry.minor_version,
    )

    if config_entry.version == 1 and config_entry.minor_version < 2:
        new_data = dict(config_entry.data)
        steam_id = str(new_data.get(CONF_STEAM_ID, "")).strip()
        api_key = str(new_data.get(CONF_API_KEY, "")).strip()
        new_data[CONF_STEAM_ID] = steam_id
        new_data[CONF_API_KEY] = api_key

        unique_id = config_entry.unique_id
        if not unique_id and steam_id:
            existing_unique_ids = {
                entry.unique_id
                for entry in hass.config_entries.async_entries(DOMAIN)
                if entry.entry_id != config_entry.entry_id and entry.unique_id
            }
            if steam_id not in existing_unique_ids:
                unique_id = steam_id

        hass.config_entries.async_update_entry(
            config_entry,
            data=new_data,
            unique_id=unique_id,
            minor_version=2,
        )
        _LOGGER.info(
            "Migrated Steam Dashboard config entry '%s' to version 1.2",
            config_entry.entry_id,
        )

    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: SteamDashboardConfigEntry
) -> bool:
    """Set up Steam Dashboard from a config entry."""
    coordinator = SteamDashboardCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: SteamDashboardConfigEntry
) -> bool:
    """Unload a Steam Dashboard config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
