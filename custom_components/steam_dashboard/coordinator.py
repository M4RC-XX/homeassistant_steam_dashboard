"""DataUpdateCoordinator for the Steam Dashboard integration."""
from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_API_KEY,
    CONF_INCLUDE_FREE_GAMES,
    CONF_SCAN_INTERVAL,
    CONF_STEAM_ID,
    DEFAULT_INCLUDE_FREE_GAMES,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .steam_api import (
    SteamAPIClient,
    SteamAPIError,
    SteamAuthError,
    SteamData,
    SteamRateLimitError,
)

_LOGGER = logging.getLogger(__name__)


class SteamDashboardCoordinator(DataUpdateCoordinator[SteamData]):
    """Coordinator managing Steam Web API updates for a single Steam profile."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        """Initialize the Steam Dashboard coordinator."""
        scan_interval = int(
            config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        include_free_games = bool(
            config_entry.options.get(
                CONF_INCLUDE_FREE_GAMES, DEFAULT_INCLUDE_FREE_GAMES
            )
        )
        self.steam_id: str = config_entry.data[CONF_STEAM_ID]
        self.client = SteamAPIClient(
            api_key=config_entry.data[CONF_API_KEY],
            steam_id=self.steam_id,
            session=async_get_clientsession(hass),
            include_free_games=include_free_games,
        )

        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN}_{self.steam_id}",
            update_interval=timedelta(seconds=scan_interval),
        )

    async def _async_update_data(self) -> SteamData:
        """Fetch latest data from the Steam Web API."""
        try:
            return await self.client.fetch_data()
        except SteamAuthError as err:
            raise ConfigEntryAuthFailed(
                "Steam Web API key is invalid or has been revoked"
            ) from err
        except SteamRateLimitError as err:
            raise UpdateFailed(
                f"Steam API rate limit exceeded: {err}",
                retry_after=err.retry_after,
            ) from err
        except SteamAPIError as err:
            raise UpdateFailed(f"Error communicating with Steam API: {err}") from err
