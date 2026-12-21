"""Base entity class for Steam Dashboard entities."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, STEAM_PROFILE_URL
from .coordinator import SteamDashboardCoordinator


class SteamDashboardEntity(CoordinatorEntity[SteamDashboardCoordinator]):
    """Base entity grouping all Steam Dashboard entities under one service device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SteamDashboardCoordinator) -> None:
        """Initialize the base Steam entity."""
        super().__init__(coordinator)
        steam_id = coordinator.steam_id
        personaname = (
            coordinator.data.personaname
            if coordinator.data and coordinator.data.personaname
            else steam_id
        )
        profile_url = (
            coordinator.data.profile_url
            if coordinator.data and coordinator.data.profile_url
            else STEAM_PROFILE_URL.format(steam_id=steam_id)
        )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, steam_id)},
            name=f"Steam ({personaname})",
            manufacturer="Valve",
            model="Steam Account",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=profile_url,
        )
