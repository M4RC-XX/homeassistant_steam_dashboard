"""Constants for the Steam Dashboard integration."""
from __future__ import annotations

DOMAIN = "steam_dashboard"

CONF_API_KEY = "api_key"
CONF_STEAM_ID = "steam_id"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_INCLUDE_FREE_GAMES = "include_free_games"

DEFAULT_SCAN_INTERVAL = 300  # 5 minutes (seconds)
MIN_SCAN_INTERVAL = 60
MAX_SCAN_INTERVAL = 3600
DEFAULT_INCLUDE_FREE_GAMES = True

API_BASE_URL = "https://api.steampowered.com"
API_TIMEOUT_SECONDS = 15

STEAM_API_KEY_URL = "https://steamcommunity.com/dev/apikey"
STEAM_PROFILE_URL = "https://steamcommunity.com/profiles/{steam_id}"
STEAM_GAME_STORE_URL = "https://store.steampowered.com/app/{game_id}"
STEAM_GAME_COVER_URL = (
    "https://cdn.cloudflare.steamstatic.com/steam/apps/{game_id}/header.jpg"
)

STATUS_OFFLINE = "offline"
STATUS_ONLINE = "online"
STATUS_BUSY = "busy"
STATUS_AWAY = "away"
STATUS_SNOOZE = "snooze"
STATUS_LOOKING_TO_TRADE = "looking_to_trade"
STATUS_LOOKING_TO_PLAY = "looking_to_play"
STATUS_PLAYING = "playing"
STATUS_PRIVATE = "private"

STATUS_OPTIONS: list[str] = [
    STATUS_OFFLINE,
    STATUS_ONLINE,
    STATUS_BUSY,
    STATUS_AWAY,
    STATUS_SNOOZE,
    STATUS_LOOKING_TO_TRADE,
    STATUS_LOOKING_TO_PLAY,
    STATUS_PLAYING,
    STATUS_PRIVATE,
]

PERSONA_STATE_MAP: dict[int, str] = {
    0: STATUS_OFFLINE,
    1: STATUS_ONLINE,
    2: STATUS_BUSY,
    3: STATUS_AWAY,
    4: STATUS_SNOOZE,
    5: STATUS_LOOKING_TO_TRADE,
    6: STATUS_LOOKING_TO_PLAY,
}

BAN_STATUS_CLEAN = "clean"
BAN_STATUS_BANNED = "banned"
BAN_STATUS_OPTIONS: list[str] = [BAN_STATUS_CLEAN, BAN_STATUS_BANNED]

VISIBILITY_PUBLIC = "public"
VISIBILITY_PRIVATE = "private"
