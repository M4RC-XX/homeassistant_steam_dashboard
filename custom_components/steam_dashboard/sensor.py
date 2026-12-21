"""Sensor platform for the Steam Dashboard integration."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SteamDashboardConfigEntry
from .const import BAN_STATUS_OPTIONS, STATUS_OPTIONS
from .coordinator import SteamDashboardCoordinator
from .entity import SteamDashboardEntity
from .steam_api import SteamData


@dataclass(frozen=True, kw_only=True)
class SteamSensorEntityDescription(SensorEntityDescription):
    """Describes a Steam Dashboard sensor entity."""

    value_fn: Callable[[SteamData], str | int | float | datetime | None]
    attributes_fn: Callable[[SteamData], dict[str, Any] | None] | None = None
    picture_fn: Callable[[SteamData], str | None] | None = None


def _status_attributes(data: SteamData) -> dict[str, Any]:
    """Return extra state attributes for the main status sensor."""
    attrs: dict[str, Any] = {
        "personaname": data.personaname,
        "visibility": data.visibility,
        "profile_url": data.profile_url,
    }
    if data.current_game:
        attrs["current_game"] = data.current_game
    if data.game_id:
        attrs["game_id"] = data.game_id
    if data.game_cover_url:
        attrs["game_cover_url"] = data.game_cover_url
    if data.avatar:
        attrs["avatar_url"] = data.avatar
    return attrs


def _current_game_attributes(data: SteamData) -> dict[str, Any] | None:
    """Return extra state attributes for the current game sensor."""
    if not data.current_game:
        return None
    attrs: dict[str, Any] = {}
    if data.game_id:
        attrs["game_id"] = data.game_id
    if data.game_cover_url:
        attrs["game_cover_url"] = data.game_cover_url
    if data.game_store_url:
        attrs["game_store_url"] = data.game_store_url
    return attrs or None


def _recent_playtime_attributes(data: SteamData) -> dict[str, Any] | None:
    """Return recently played games list as extra attributes."""
    if not data.recent_games:
        return None
    return {
        "recent_games": [
            {
                "app_id": game.app_id,
                "name": game.name,
                "playtime_2weeks_hours": game.playtime_2weeks_hours,
                "playtime_forever_hours": game.playtime_forever_hours,
            }
            for game in data.recent_games
        ]
    }


def _ban_attributes(data: SteamData) -> dict[str, Any] | None:
    """Return detailed VAC, Community, and Game ban attributes."""
    if data.ban_status is None:
        return None
    return {
        "vac_banned": data.vac_banned,
        "community_banned": data.community_banned,
        "number_of_vac_bans": data.number_of_vac_bans,
        "number_of_game_bans": data.number_of_game_bans,
        "days_since_last_ban": data.days_since_last_ban,
        "economy_ban": data.economy_ban,
    }


# Note: The 'key' values of the original 9 sensors match v1.0.x unique_ids
# ("{steam_id}_{key}") verbatim so existing users keep their entity IDs and history.
SENSOR_DESCRIPTIONS: tuple[SteamSensorEntityDescription, ...] = (
    SteamSensorEntityDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUS_OPTIONS,
        value_fn=lambda data: data.status,
        attributes_fn=_status_attributes,
        picture_fn=lambda data: data.avatar,
    ),
    SteamSensorEntityDescription(
        key="current_game",
        translation_key="current_game",
        value_fn=lambda data: data.current_game,
        attributes_fn=_current_game_attributes,
        picture_fn=lambda data: data.game_cover_url,
    ),
    SteamSensorEntityDescription(
        key="level",
        translation_key="level",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.level,
    ),
    SteamSensorEntityDescription(
        key="game_count",
        translation_key="game_count",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.game_count,
    ),
    SteamSensorEntityDescription(
        key="playtime_total",
        translation_key="playtime_total",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=1,
        value_fn=lambda data: data.playtime_total,
    ),
    SteamSensorEntityDescription(
        key="playtime_2weeks",
        translation_key="playtime_2weeks",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda data: data.playtime_2weeks,
        attributes_fn=_recent_playtime_attributes,
    ),
    SteamSensorEntityDescription(
        key="friends_count",
        translation_key="friends_count",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.friends_count,
    ),
    SteamSensorEntityDescription(
        key="ban_status",
        translation_key="ban_status",
        device_class=SensorDeviceClass.ENUM,
        options=BAN_STATUS_OPTIONS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.ban_status,
        attributes_fn=_ban_attributes,
    ),
    SteamSensorEntityDescription(
        key="last_logoff",
        translation_key="last_logoff",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda data: data.last_logoff,
    ),
    SteamSensorEntityDescription(
        key="time_created",
        translation_key="time_created",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.time_created,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SteamDashboardConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Steam Dashboard sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        SteamDashboardSensor(coordinator, description)
        for description in SENSOR_DESCRIPTIONS
    )


class SteamDashboardSensor(SteamDashboardEntity, SensorEntity):
    """Representation of a Steam Dashboard sensor."""

    entity_description: SteamSensorEntityDescription

    def __init__(
        self,
        coordinator: SteamDashboardCoordinator,
        description: SteamSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.steam_id}_{description.key}"

    @property
    def native_value(self) -> str | int | float | datetime | None:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes if provided by the description."""
        if (
            self.coordinator.data is None
            or self.entity_description.attributes_fn is None
        ):
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)

    @property
    def entity_picture(self) -> str | None:
        """Return the entity picture URL if provided by the description."""
        if (
            self.coordinator.data is None
            or self.entity_description.picture_fn is None
        ):
            return None
        return self.entity_description.picture_fn(self.coordinator.data)
