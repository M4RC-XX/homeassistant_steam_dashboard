"""Binary sensor platform for the Steam Dashboard integration."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SteamDashboardConfigEntry
from .coordinator import SteamDashboardCoordinator
from .entity import SteamDashboardEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SteamDashboardConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Steam Dashboard binary sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities([SteamBanBinarySensor(coordinator)])


class SteamBanBinarySensor(SteamDashboardEntity, BinarySensorEntity):
    """Binary sensor indicating whether the Steam account has active bans."""

    _attr_translation_key = "ban_problem"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SteamDashboardCoordinator) -> None:
        """Initialize the ban binary sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.steam_id}_ban_problem"

    @property
    def is_on(self) -> bool | None:
        """Return True if the account has an active VAC, Community, or Game ban."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.is_banned

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return detailed ban information as attributes."""
        data = self.coordinator.data
        if data is None or data.ban_status is None:
            return None
        return {
            "vac_banned": data.vac_banned,
            "community_banned": data.community_banned,
            "number_of_vac_bans": data.number_of_vac_bans,
            "number_of_game_bans": data.number_of_game_bans,
            "days_since_last_ban": data.days_since_last_ban,
            "economy_ban": data.economy_ban,
        }
