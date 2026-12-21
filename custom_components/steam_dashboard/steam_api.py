"""Steam Web API client for Home Assistant."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import re
from typing import Any
from urllib.parse import urlparse

import aiohttp

from .const import (
    API_BASE_URL,
    API_TIMEOUT_SECONDS,
    BAN_STATUS_BANNED,
    BAN_STATUS_CLEAN,
    PERSONA_STATE_MAP,
    STATUS_OFFLINE,
    STATUS_PLAYING,
    STATUS_PRIVATE,
    STEAM_GAME_COVER_URL,
    STEAM_GAME_STORE_URL,
    STEAM_PROFILE_URL,
    VISIBILITY_PRIVATE,
    VISIBILITY_PUBLIC,
)

_LOGGER = logging.getLogger(__name__)

_STEAM_ID64_RE = re.compile(r"^\d{17}$")
_VANITY_URL_RE = re.compile(r"^/id/([^/?#]+)")
_PROFILE_URL_RE = re.compile(r"^/profiles/(\d{17})")


class SteamAPIError(Exception):
    """Base exception for Steam API errors."""


class SteamAuthError(SteamAPIError):
    """Exception raised when authentication fails (invalid API key)."""


class SteamRateLimitError(SteamAPIError):
    """Exception raised when Steam API rate limits requests."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        """Initialize the rate limit error."""
        super().__init__(message)
        self.retry_after = retry_after


class SteamNotFoundError(SteamAPIError):
    """Exception raised when a Steam profile or vanity URL cannot be found."""


@dataclass(slots=True)
class SteamRecentGame:
    """Representation of a recently played Steam game."""

    app_id: int
    name: str
    playtime_2weeks_hours: float
    playtime_forever_hours: float


@dataclass(slots=True)
class SteamData:
    """Typed container for Steam profile and statistics data."""

    steam_id: str
    personaname: str | None = None
    visibility: str = VISIBILITY_PRIVATE
    status: str | None = None
    avatar: str | None = None
    profile_url: str | None = None
    current_game: str | None = None
    game_id: str | None = None
    game_cover_url: str | None = None
    game_store_url: str | None = None
    level: int | None = None
    game_count: int | None = None
    playtime_total: float | None = None
    playtime_2weeks: float | None = None
    recent_games: list[SteamRecentGame] = field(default_factory=list)
    friends_count: int | None = None
    ban_status: str | None = None
    vac_banned: bool | None = None
    community_banned: bool | None = None
    number_of_vac_bans: int | None = None
    number_of_game_bans: int | None = None
    days_since_last_ban: int | None = None
    economy_ban: str | None = None
    last_logoff: datetime | None = None
    time_created: datetime | None = None

    @property
    def is_banned(self) -> bool | None:
        """Return whether the account has any active VAC, Community, or Game ban."""
        if self.ban_status is None:
            return None
        return self.ban_status == BAN_STATUS_BANNED


def extract_steam_identifier(raw_input: str) -> tuple[str | None, str | None]:
    """Parse user input into either a 17-digit SteamID64 or a vanity name.

    Returns a tuple of (steam_id64, vanity_name). Exactly one of them is non-None
    if parsing succeeds, or (None, None) if the input is empty/invalid.
    """
    value = raw_input.strip()
    if not value:
        return None, None

    if _STEAM_ID64_RE.match(value):
        return value, None

    if value.startswith(("http://", "https://")) or "steamcommunity.com/" in value:
        normalized = value if value.startswith(("http://", "https://")) else f"https://{value}"
        parsed = urlparse(normalized)
        if parsed.hostname and parsed.hostname.endswith("steamcommunity.com"):
            profile_match = _PROFILE_URL_RE.match(parsed.path)
            if profile_match:
                return profile_match.group(1), None
            vanity_match = _VANITY_URL_RE.match(parsed.path)
            if vanity_match:
                return None, vanity_match.group(1)
        return None, None

    # Allow bare custom vanity names (letters, digits, underscores, hyphens)
    if re.match(r"^[A-Za-z0-9_-]{2,64}$", value):
        return None, value

    return None, None


class SteamAPIClient:
    """Async client for communicating with the Steam Web API."""

    def __init__(
        self,
        api_key: str,
        steam_id: str,
        session: aiohttp.ClientSession,
        include_free_games: bool = True,
    ) -> None:
        """Initialize the Steam API client."""
        self._api_key = api_key
        self._steam_id = steam_id
        self._session = session
        self._include_free_games = include_free_games
        self._timeout = aiohttp.ClientTimeout(total=API_TIMEOUT_SECONDS)

    def _sanitize_error(self, err: Exception) -> str:
        """Ensure the API key never leaks into exception messages or logs."""
        text = str(err)
        if self._api_key and self._api_key in text:
            return text.replace(self._api_key, "***")
        return text

    async def _request_json(
        self,
        endpoint: str,
        params: dict[str, Any],
        *,
        allow_unauthorized_private: bool = False,
    ) -> dict[str, Any] | None:
        """Execute a GET request against the Steam Web API."""
        url = f"{API_BASE_URL}/{endpoint.lstrip('/')}"
        query_params = {"key": self._api_key, **params}

        try:
            async with self._session.get(
                url, params=query_params, timeout=self._timeout
            ) as response:
                if response.status == 403:
                    raise SteamAuthError("Steam API key rejected (HTTP 403)")
                if response.status == 401:
                    if allow_unauthorized_private:
                        return None
                    raise SteamAuthError("Unauthorized request to Steam API (HTTP 401)")
                if response.status == 429:
                    retry_header = response.headers.get("Retry-After")
                    retry_after: float | None = None
                    if retry_header:
                        try:
                            retry_after = float(retry_header)
                        except ValueError:
                            retry_after = None
                    raise SteamRateLimitError(
                        "Steam API rate limit exceeded (HTTP 429)",
                        retry_after=retry_after,
                    )
                if response.status >= 400:
                    raise SteamAPIError(
                        f"Steam API request to {endpoint} failed with HTTP {response.status}"
                    )

                payload = await response.json(content_type=None)
                if not isinstance(payload, dict):
                    raise SteamAPIError(
                        f"Unexpected non-object JSON payload from {endpoint}"
                    )
                return payload

        except (SteamAuthError, SteamRateLimitError, SteamAPIError):
            raise
        except TimeoutError as err:
            raise SteamAPIError(
                f"Timeout while communicating with Steam API ({endpoint})"
            ) from err
        except aiohttp.ClientError as err:
            raise SteamAPIError(
                f"Connection error during Steam API request ({endpoint}): "
                f"{self._sanitize_error(err)}"
            ) from err
        except ValueError as err:
            raise SteamAPIError(
                f"Invalid JSON received from Steam API ({endpoint})"
            ) from err

    async def resolve_vanity_url(self, vanity_name: str) -> str:
        """Resolve a Steam vanity URL name into a 17-digit SteamID64."""
        payload = await self._request_json(
            "ISteamUser/ResolveVanityURL/v0001/",
            {"vanityurl": vanity_name},
        )
        response = (payload or {}).get("response", {})
        if response.get("success") == 1 and response.get("steamid"):
            return str(response["steamid"])
        raise SteamNotFoundError(f"Steam vanity profile '{vanity_name}' not found")

    async def validate_credentials(self) -> dict[str, str]:
        """Validate the API key and SteamID64 by fetching the player summary."""
        payload = await self._request_json(
            "ISteamUser/GetPlayerSummaries/v0002/",
            {"steamids": self._steam_id},
        )
        players = (payload or {}).get("response", {}).get("players", [])
        if not players:
            raise SteamNotFoundError(
                f"Steam profile for SteamID64 '{self._steam_id}' not found"
            )
        player = players[0]
        return {
            "steam_id": self._steam_id,
            "personaname": str(player.get("personaname") or self._steam_id),
        }

    async def fetch_data(self) -> SteamData:
        """Fetch Steam profile summary and related gaming statistics."""
        data = SteamData(
            steam_id=self._steam_id,
            profile_url=STEAM_PROFILE_URL.format(steam_id=self._steam_id),
        )

        # 1. Player summary (required — errors propagate to the coordinator)
        summary_json = await self._request_json(
            "ISteamUser/GetPlayerSummaries/v0002/",
            {"steamids": self._steam_id},
        )
        players = (summary_json or {}).get("response", {}).get("players", [])
        if not players:
            raise SteamNotFoundError(
                f"Steam profile '{self._steam_id}' was not returned by Steam API"
            )

        player = players[0]
        data.personaname = player.get("personaname")
        data.avatar = player.get("avatarfull") or player.get("avatarmedium")
        if player.get("profileurl"):
            data.profile_url = player["profileurl"]

        if "lastlogoff" in player and player["lastlogoff"]:
            data.last_logoff = datetime.fromtimestamp(
                player["lastlogoff"], tz=timezone.utc
            )
        if "timecreated" in player and player["timecreated"]:
            data.time_created = datetime.fromtimestamp(
                player["timecreated"], tz=timezone.utc
            )

        # 1 = Private / Friends-Only, 3 = Public
        visibility = player.get("communityvisibilitystate", 1)
        if visibility != 3:
            data.visibility = VISIBILITY_PRIVATE
            data.status = STATUS_PRIVATE
            # Ban status is still publicly queryable even for private profiles
            await self._populate_bans(data)
            return data

        data.visibility = VISIBILITY_PUBLIC
        game_name = player.get("gameextrainfo")
        game_id = player.get("gameid")
        if game_name:
            data.status = STATUS_PLAYING
            data.current_game = str(game_name)
            if game_id:
                data.game_id = str(game_id)
                data.game_cover_url = STEAM_GAME_COVER_URL.format(game_id=game_id)
                data.game_store_url = STEAM_GAME_STORE_URL.format(game_id=game_id)
        else:
            personastate = int(player.get("personastate", 0))
            data.status = PERSONA_STATE_MAP.get(personastate, STATUS_OFFLINE)

        # 2. Fetch secondary endpoints in parallel; partial privacy failures
        # must not break the whole update, while auth/rate-limit errors escalate.
        results = await asyncio.gather(
            self._populate_level(data),
            self._populate_owned_games(data),
            self._populate_recent_games(data),
            self._populate_friends(data),
            self._populate_bans(data),
            return_exceptions=True,
        )

        for result in results:
            if isinstance(result, (SteamAuthError, SteamRateLimitError)):
                raise result
            if isinstance(result, Exception):
                _LOGGER.debug(
                    "Optional Steam endpoint failed for %s: %s",
                    self._steam_id,
                    self._sanitize_error(result),
                )

        return data

    async def _populate_level(self, data: SteamData) -> None:
        """Fetch Steam player level."""
        level_json = await self._request_json(
            "IPlayerService/GetSteamLevel/v1/",
            {"steamid": self._steam_id},
        )
        response = (level_json or {}).get("response", {})
        if "player_level" in response:
            data.level = int(response["player_level"])

    async def _populate_owned_games(self, data: SteamData) -> None:
        """Fetch total owned games count and overall playtime."""
        params: dict[str, Any] = {
            "steamid": self._steam_id,
            "include_played_free_games": 1 if self._include_free_games else 0,
        }
        games_json = await self._request_json(
            "IPlayerService/GetOwnedGames/v0001/",
            params,
        )
        response = (games_json or {}).get("response", {})
        if not response:
            return
        if "game_count" in response:
            data.game_count = int(response["game_count"])
        games = response.get("games")
        if isinstance(games, list):
            total_mins = sum(int(game.get("playtime_forever", 0)) for game in games)
            data.playtime_total = round(total_mins / 60, 1)
        elif data.game_count == 0:
            data.playtime_total = 0.0

    async def _populate_recent_games(self, data: SteamData) -> None:
        """Fetch playtime and games played in the last 2 weeks."""
        recent_json = await self._request_json(
            "IPlayerService/GetRecentlyPlayedGames/v0001/",
            {"steamid": self._steam_id},
        )
        response = (recent_json or {}).get("response", {})
        if not response:
            return

        games = response.get("games")
        if isinstance(games, list):
            recent_mins = sum(int(game.get("playtime_2weeks", 0)) for game in games)
            data.playtime_2weeks = round(recent_mins / 60, 1)
            data.recent_games = [
                SteamRecentGame(
                    app_id=int(game.get("appid", 0)),
                    name=str(game.get("name", "Unknown")),
                    playtime_2weeks_hours=round(
                        int(game.get("playtime_2weeks", 0)) / 60, 1
                    ),
                    playtime_forever_hours=round(
                        int(game.get("playtime_forever", 0)) / 60, 1
                    ),
                )
                for game in games[:10]
            ]
        elif response.get("total_count") == 0:
            data.playtime_2weeks = 0.0
            data.recent_games = []

    async def _populate_friends(self, data: SteamData) -> None:
        """Fetch Steam friends count (returns HTTP 401 if friends list is private)."""
        friends_json = await self._request_json(
            "ISteamUser/GetFriendList/v0001/",
            {"steamid": self._steam_id, "relationship": "friend"},
            allow_unauthorized_private=True,
        )
        if not friends_json:
            return
        friends = friends_json.get("friendslist", {}).get("friends")
        if isinstance(friends, list):
            data.friends_count = len(friends)

    async def _populate_bans(self, data: SteamData) -> None:
        """Fetch VAC, Community, and Game ban status."""
        bans_json = await self._request_json(
            "ISteamUser/GetPlayerBans/v1/",
            {"steamids": self._steam_id},
        )
        players = (bans_json or {}).get("players", [])
        if not players:
            return

        p_bans = players[0]
        is_vac_banned = bool(p_bans.get("VACBanned", False))
        is_comm_banned = bool(p_bans.get("CommunityBanned", False))
        num_vac_bans = int(p_bans.get("NumberOfVACBans", 0))
        num_game_bans = int(p_bans.get("NumberOfGameBans", 0))
        days_since_last_ban = int(p_bans.get("DaysSinceLastBan", 0))
        economy_ban = str(p_bans.get("EconomyBan", "none"))

        data.vac_banned = is_vac_banned
        data.community_banned = is_comm_banned
        data.number_of_vac_bans = num_vac_bans
        data.number_of_game_bans = num_game_bans
        data.days_since_last_ban = days_since_last_ban
        data.economy_ban = economy_ban

        if is_vac_banned or is_comm_banned or num_game_bans > 0:
            data.ban_status = BAN_STATUS_BANNED
        else:
            data.ban_status = BAN_STATUS_CLEAN
