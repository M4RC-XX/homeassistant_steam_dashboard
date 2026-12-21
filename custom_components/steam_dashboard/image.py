"""Image platform for the Steam Dashboard integration."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.image import ImageEntity, ImageEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import SteamDashboardConfigEntry
from .coordinator import SteamDashboardCoordinator
from .entity import SteamDashboardEntity
from .steam_api import SteamData


@dataclass(frozen=True, kw_only=True)
class SteamImageEntityDescription(ImageEntityDescription):
    """Describes a Steam Dashboard image entity."""

    url_fn: Callable[[SteamData], str | None]


IMAGE_DESCRIPTIONS: tuple[SteamImageEntityDescription, ...] = (
    SteamImageEntityDescription(
        key="avatar",
        translation_key="avatar",
        url_fn=lambda data: data.avatar,
    ),
    SteamImageEntityDescription(
        key="current_game_cover",
        translation_key="current_game_cover",
        url_fn=lambda data: data.game_cover_url,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SteamDashboardConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Steam Dashboard image entities from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        SteamDashboardImageEntity(hass, coordinator, description)
        for description in IMAGE_DESCRIPTIONS
    )


class SteamDashboardImageEntity(SteamDashboardEntity, ImageEntity):
    """Image entity serving Steam profile avatars and current game covers."""

    entity_description: SteamImageEntityDescription

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: SteamDashboardCoordinator,
        description: SteamImageEntityDescription,
    ) -> None:
        """Initialize the image entity."""
        SteamDashboardEntity.__init__(self, coordinator)
        ImageEntity.__init__(self, hass)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.steam_id}_{description.key}"
        self._update_image_url()

    def _update_image_url(self) -> None:
        """Sync the image URL with the latest coordinator data."""
        new_url = (
            self.entity_description.url_fn(self.coordinator.data)
            if self.coordinator.data is not None
            else None
        )
        if new_url != self._attr_image_url:
            self._attr_image_url = new_url
            self._cached_image = None
            self._attr_image_last_updated = (
                dt_util.utcnow() if new_url is not None else None
            )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._update_image_url()
        super()._handle_coordinator_update()
