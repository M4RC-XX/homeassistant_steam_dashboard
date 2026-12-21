"""Unit tests for the Steam Dashboard integration."""
from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
COMPONENT_DIR = REPO_ROOT / "custom_components" / "steam_dashboard"


def _ensure_aiohttp_stub() -> None:
    """Provide a minimal aiohttp stub if aiohttp is not installed locally."""
    if "aiohttp" in sys.modules:
        return
    if importlib.util.find_spec("aiohttp") is not None:
        return

    aiohttp_stub = types.ModuleType("aiohttp")

    class ClientError(Exception):
        """Stub aiohttp.ClientError."""

    class ClientTimeout:
        """Stub aiohttp.ClientTimeout."""

        def __init__(self, total: float | None = None) -> None:
            self.total = total

    class ClientSession:
        """Stub aiohttp.ClientSession."""

    aiohttp_stub.ClientError = ClientError  # type: ignore[attr-defined]
    aiohttp_stub.ClientTimeout = ClientTimeout  # type: ignore[attr-defined]
    aiohttp_stub.ClientSession = ClientSession  # type: ignore[attr-defined]
    sys.modules["aiohttp"] = aiohttp_stub


def _load_submodule(name: str):
    """Load a component module directly without importing homeassistant."""
    pkg_name = "steam_dashboard_testpkg"
    if pkg_name not in sys.modules:
        pkg = types.ModuleType(pkg_name)
        pkg.__path__ = [str(COMPONENT_DIR)]  # type: ignore[attr-defined]
        sys.modules[pkg_name] = pkg

    full_name = f"{pkg_name}.{name}"
    if full_name in sys.modules:
        return sys.modules[full_name]

    spec = importlib.util.spec_from_file_location(
        full_name, COMPONENT_DIR / f"{name}.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[full_name] = module
    spec.loader.exec_module(module)
    return module


_ensure_aiohttp_stub()
import aiohttp  # noqa: E402

const = _load_submodule("const")
steam_api = _load_submodule("steam_api")


class FakeResponse:
    """Minimal async context manager mocking aiohttp.ClientResponse."""

    def __init__(
        self,
        status: int = 200,
        payload: dict | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status = status
        self._payload = payload if payload is not None else {}
        self.headers = headers or {}

    async def __aenter__(self) -> FakeResponse:
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def json(self, content_type=None) -> dict:
        return self._payload


class FakeSession:
    """Mock aiohttp.ClientSession routing by endpoint substring."""

    def __init__(self, routes: dict[str, FakeResponse | Exception]) -> None:
        self._routes = routes
        self.calls: list[tuple[str, dict]] = []

    def get(self, url: str, params: dict | None = None, timeout=None):
        self.calls.append((url, dict(params or {})))
        for pattern, outcome in self._routes.items():
            if pattern in url:
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome
        raise AssertionError(f"Unexpected URL requested: {url}")


class TestSteamIdentifierParsing(unittest.TestCase):
    """Verify SteamID64, profile URL, and vanity name extraction."""

    def test_valid_steam_id64(self) -> None:
        steam_id, vanity = steam_api.extract_steam_identifier("  76561198000000001  ")
        self.assertEqual(steam_id, "76561198000000001")
        self.assertIsNone(vanity)

    def test_profile_url_with_steam_id64(self) -> None:
        steam_id, vanity = steam_api.extract_steam_identifier(
            "https://steamcommunity.com/profiles/76561198000000001/"
        )
        self.assertEqual(steam_id, "76561198000000001")
        self.assertIsNone(vanity)

    def test_vanity_profile_url(self) -> None:
        steam_id, vanity = steam_api.extract_steam_identifier(
            "https://steamcommunity.com/id/example_player/"
        )
        self.assertIsNone(steam_id)
        self.assertEqual(vanity, "example_player")

    def test_bare_vanity_name(self) -> None:
        steam_id, vanity = steam_api.extract_steam_identifier("example-player")
        self.assertIsNone(steam_id)
        self.assertEqual(vanity, "example-player")

    def test_invalid_inputs(self) -> None:
        for invalid in ("", "   ", "https://example.com/id/test", "bad name!"):
            steam_id, vanity = steam_api.extract_steam_identifier(invalid)
            self.assertIsNone(steam_id)
            self.assertIsNone(vanity)


class TestSteamAPIClient(unittest.IsolatedAsyncioTestCase):
    """Verify SteamAPIClient parsing, error handling, and secret safety."""

    TEST_STEAM_ID = "76561198000000001"
    TEST_API_KEY = "DUMMY_TEST_KEY_NOT_REAL_00000000"

    async def test_fetch_public_profile_playing(self) -> None:
        session = FakeSession(
            {
                "GetPlayerSummaries": FakeResponse(
                    payload={
                        "response": {
                            "players": [
                                {
                                    "personaname": "TestPlayer",
                                    "avatarfull": "https://avatars.example/full.jpg",
                                    "profileurl": "https://steamcommunity.com/id/testplayer/",
                                    "communityvisibilitystate": 3,
                                    "personastate": 1,
                                    "gameextrainfo": "Half-Life 2",
                                    "gameid": "220",
                                    "lastlogoff": 1700000000,
                                    "timecreated": 1500000000,
                                }
                            ]
                        }
                    }
                ),
                "GetSteamLevel": FakeResponse(
                    payload={"response": {"player_level": 42}}
                ),
                "GetOwnedGames": FakeResponse(
                    payload={
                        "response": {
                            "game_count": 2,
                            "games": [
                                {"appid": 220, "playtime_forever": 120},
                                {"appid": 730, "playtime_forever": 90},
                            ],
                        }
                    }
                ),
                "GetRecentlyPlayedGames": FakeResponse(
                    payload={
                        "response": {
                            "total_count": 1,
                            "games": [
                                {
                                    "appid": 220,
                                    "name": "Half-Life 2",
                                    "playtime_2weeks": 150,
                                    "playtime_forever": 120,
                                }
                            ],
                        }
                    }
                ),
                "GetFriendList": FakeResponse(
                    payload={
                        "friendslist": {
                            "friends": [{"steamid": "1"}, {"steamid": "2"}]
                        }
                    }
                ),
                "GetPlayerBans": FakeResponse(
                    payload={
                        "players": [
                            {
                                "VACBanned": False,
                                "CommunityBanned": False,
                                "NumberOfVACBans": 0,
                                "NumberOfGameBans": 0,
                                "DaysSinceLastBan": 0,
                                "EconomyBan": "none",
                            }
                        ]
                    }
                ),
            }
        )

        client = steam_api.SteamAPIClient(
            self.TEST_API_KEY, self.TEST_STEAM_ID, session, include_free_games=True
        )
        data = await client.fetch_data()

        self.assertEqual(data.personaname, "TestPlayer")
        self.assertEqual(data.status, const.STATUS_PLAYING)
        self.assertEqual(data.current_game, "Half-Life 2")
        self.assertEqual(data.game_id, "220")
        self.assertEqual(data.level, 42)
        self.assertEqual(data.game_count, 2)
        self.assertEqual(data.playtime_total, 3.5)
        self.assertEqual(data.playtime_2weeks, 2.5)
        self.assertEqual(len(data.recent_games), 1)
        self.assertEqual(data.friends_count, 2)
        self.assertEqual(data.ban_status, const.BAN_STATUS_CLEAN)
        self.assertFalse(data.is_banned)
        self.assertIsNotNone(data.last_logoff)
        self.assertIsNotNone(data.time_created)

        # Verify API key is passed in query params, never interpolated into the URL
        for url, params in session.calls:
            self.assertNotIn(self.TEST_API_KEY, url)
            self.assertEqual(params.get("key"), self.TEST_API_KEY)

    async def test_recent_playtime_zero_when_no_recent_games(self) -> None:
        session = FakeSession(
            {
                "GetPlayerSummaries": FakeResponse(
                    payload={
                        "response": {
                            "players": [
                                {
                                    "personaname": "IdlePlayer",
                                    "communityvisibilitystate": 3,
                                    "personastate": 0,
                                }
                            ]
                        }
                    }
                ),
                "GetSteamLevel": FakeResponse(payload={"response": {}}),
                "GetOwnedGames": FakeResponse(payload={"response": {"game_count": 0}}),
                "GetRecentlyPlayedGames": FakeResponse(
                    payload={"response": {"total_count": 0}}
                ),
                "GetFriendList": FakeResponse(status=401),
                "GetPlayerBans": FakeResponse(payload={"players": []}),
            }
        )
        client = steam_api.SteamAPIClient(
            self.TEST_API_KEY, self.TEST_STEAM_ID, session
        )
        data = await client.fetch_data()

        self.assertEqual(data.status, const.STATUS_OFFLINE)
        self.assertEqual(data.playtime_total, 0.0)
        self.assertEqual(data.playtime_2weeks, 0.0)
        self.assertIsNone(data.friends_count)

    async def test_private_profile_handles_gracefully(self) -> None:
        session = FakeSession(
            {
                "GetPlayerSummaries": FakeResponse(
                    payload={
                        "response": {
                            "players": [
                                {
                                    "personaname": "PrivatePlayer",
                                    "communityvisibilitystate": 1,
                                }
                            ]
                        }
                    }
                ),
                "GetPlayerBans": FakeResponse(
                    payload={
                        "players": [
                            {
                                "VACBanned": True,
                                "CommunityBanned": False,
                                "NumberOfVACBans": 1,
                                "NumberOfGameBans": 0,
                                "DaysSinceLastBan": 120,
                                "EconomyBan": "none",
                            }
                        ]
                    }
                ),
            }
        )
        client = steam_api.SteamAPIClient(
            self.TEST_API_KEY, self.TEST_STEAM_ID, session
        )
        data = await client.fetch_data()

        self.assertEqual(data.status, const.STATUS_PRIVATE)
        self.assertEqual(data.visibility, const.VISIBILITY_PRIVATE)
        self.assertEqual(data.ban_status, const.BAN_STATUS_BANNED)
        self.assertTrue(data.is_banned)
        self.assertIsNone(data.level)

    async def test_auth_error_raises_steam_auth_error(self) -> None:
        session = FakeSession({"GetPlayerSummaries": FakeResponse(status=403)})
        client = steam_api.SteamAPIClient(
            self.TEST_API_KEY, self.TEST_STEAM_ID, session
        )
        with self.assertRaises(steam_api.SteamAuthError):
            await client.fetch_data()

    async def test_rate_limit_parses_retry_after(self) -> None:
        session = FakeSession(
            {
                "GetPlayerSummaries": FakeResponse(
                    status=429, headers={"Retry-After": "120"}
                )
            }
        )
        client = steam_api.SteamAPIClient(
            self.TEST_API_KEY, self.TEST_STEAM_ID, session
        )
        with self.assertRaises(steam_api.SteamRateLimitError) as ctx:
            await client.fetch_data()
        self.assertEqual(ctx.exception.retry_after, 120.0)

    async def test_api_key_redacted_in_client_errors(self) -> None:
        session = FakeSession(
            {
                "GetPlayerSummaries": aiohttp.ClientError(
                    f"Connection failed for key={self.TEST_API_KEY}"
                )
            }
        )
        client = steam_api.SteamAPIClient(
            self.TEST_API_KEY, self.TEST_STEAM_ID, session
        )
        with self.assertRaises(steam_api.SteamAPIError) as ctx:
            await client.fetch_data()
        self.assertNotIn(self.TEST_API_KEY, str(ctx.exception))
        self.assertIn("***", str(ctx.exception))

    async def test_resolve_vanity_url(self) -> None:
        session = FakeSession(
            {
                "ResolveVanityURL": FakeResponse(
                    payload={"response": {"success": 1, "steamid": self.TEST_STEAM_ID}}
                )
            }
        )
        client = steam_api.SteamAPIClient(self.TEST_API_KEY, "", session)
        resolved = await client.resolve_vanity_url("example_player")
        self.assertEqual(resolved, self.TEST_STEAM_ID)


class TestMetadataAndBackwardsCompatibility(unittest.TestCase):
    """Verify metadata files, translation parity, and v1.0.x unique_id preservation."""

    def test_hacs_and_manifest_valid(self) -> None:
        hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
        manifest = json.loads(
            (COMPONENT_DIR / "manifest.json").read_text(encoding="utf-8")
        )

        self.assertEqual(hacs["name"], "Steam Dashboard")
        self.assertNotIn("iot_class", hacs)
        self.assertTrue(hacs["zip_release"])
        self.assertEqual(hacs["filename"], "steam_dashboard.zip")
        self.assertEqual(manifest["domain"], "steam_dashboard")
        self.assertEqual(manifest["iot_class"], "cloud_polling")
        self.assertEqual(manifest["integration_type"], "service")
        self.assertTrue(manifest["config_flow"])

    def test_translations_and_strings_key_parity(self) -> None:
        strings = json.loads((COMPONENT_DIR / "strings.json").read_text(encoding="utf-8"))
        en = json.loads(
            (COMPONENT_DIR / "translations" / "en.json").read_text(encoding="utf-8")
        )
        de = json.loads(
            (COMPONENT_DIR / "translations" / "de.json").read_text(encoding="utf-8")
        )

        def collect_keys(obj: dict, prefix: str = "") -> set[str]:
            keys: set[str] = set()
            for key, val in obj.items():
                path = f"{prefix}.{key}" if prefix else key
                if isinstance(val, dict):
                    keys |= collect_keys(val, path)
                else:
                    keys.add(path)
            return keys

        self.assertEqual(collect_keys(strings), collect_keys(en))
        self.assertEqual(collect_keys(strings), collect_keys(de))

        # Hassfest rejects hardcoded URLs inside translation files
        for name, content in (("strings.json", strings), ("en.json", en), ("de.json", de)):
            serialized = json.dumps(content)
            self.assertNotIn("http://", serialized, f"Found URL in {name}")
            self.assertNotIn("https://", serialized, f"Found URL in {name}")

    def test_legacy_sensor_unique_id_keys_preserved(self) -> None:
        """All 9 v1.0.x sensor keys must remain intact to preserve history."""
        legacy_keys = {
            "status",
            "level",
            "game_count",
            "playtime_total",
            "playtime_2weeks",
            "friends_count",
            "ban_status",
            "last_logoff",
            "time_created",
        }
        sensor_source = (COMPONENT_DIR / "sensor.py").read_text(encoding="utf-8")
        tree = ast.parse(sensor_source)
        found_keys: set[str] = set()
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "SteamSensorEntityDescription"
            ):
                for kw in node.keywords:
                    if kw.arg == "key" and isinstance(kw.value, ast.Constant):
                        found_keys.add(str(kw.value.value))

        self.assertTrue(
            legacy_keys.issubset(found_keys),
            f"Missing legacy sensor keys: {legacy_keys - found_keys}",
        )

        icons = json.loads((COMPONENT_DIR / "icons.json").read_text(encoding="utf-8"))
        icon_sensor_keys = set(icons["entity"]["sensor"].keys())
        self.assertEqual(found_keys, icon_sensor_keys)


class TestConfigEntryMigration(unittest.IsolatedAsyncioTestCase):
    """Verify v1.0.x config entries migrate cleanly to minor_version 2 without data loss."""

    async def test_migrate_v1_entry_sets_unique_id_and_preserves_data(self) -> None:
        # Install minimal homeassistant stubs just for loading __init__.py
        ha_mod = types.ModuleType("homeassistant")
        ha_ce = types.ModuleType("homeassistant.config_entries")
        ha_const = types.ModuleType("homeassistant.const")
        ha_core = types.ModuleType("homeassistant.core")
        ha_exc = types.ModuleType("homeassistant.exceptions")
        ha_helpers = types.ModuleType("homeassistant.helpers")
        ha_aio = types.ModuleType("homeassistant.helpers.aiohttp_client")
        ha_coord = types.ModuleType("homeassistant.helpers.update_coordinator")

        class _ConfigEntry:
            def __class_getitem__(cls, item):
                return cls

        class _Platform:
            SENSOR = "sensor"
            BINARY_SENSOR = "binary_sensor"
            IMAGE = "image"

        class _DataUpdateCoordinator:
            def __class_getitem__(cls, item):
                return cls

        ha_ce.ConfigEntry = _ConfigEntry  # type: ignore[attr-defined]
        ha_const.Platform = _Platform  # type: ignore[attr-defined]
        ha_core.HomeAssistant = object  # type: ignore[attr-defined]
        ha_exc.ConfigEntryAuthFailed = Exception  # type: ignore[attr-defined]
        ha_aio.async_get_clientsession = lambda hass: None  # type: ignore[attr-defined]
        ha_coord.DataUpdateCoordinator = _DataUpdateCoordinator  # type: ignore[attr-defined]
        ha_coord.UpdateFailed = Exception  # type: ignore[attr-defined]

        stubs = {
            "homeassistant": ha_mod,
            "homeassistant.config_entries": ha_ce,
            "homeassistant.const": ha_const,
            "homeassistant.core": ha_core,
            "homeassistant.exceptions": ha_exc,
            "homeassistant.helpers": ha_helpers,
            "homeassistant.helpers.aiohttp_client": ha_aio,
            "homeassistant.helpers.update_coordinator": ha_coord,
        }
        saved = {k: sys.modules.get(k) for k in stubs}
        sys.modules.update(stubs)
        try:
            init_mod = _load_submodule("__init__")

            class DummyEntry:
                def __init__(self) -> None:
                    self.entry_id = "entry_1"
                    self.version = 1
                    self.minor_version = 1
                    self.unique_id = None
                    self.data = {
                        "steam_id": " 76561198000000001 ",
                        "api_key": " DUMMY_KEY_VALUE ",
                    }

            updated: dict = {}

            class DummyConfigEntries:
                def __init__(self, entries) -> None:
                    self._entries = entries

                def async_entries(self, domain: str):
                    return self._entries

                def async_update_entry(self, entry, **kwargs) -> None:
                    updated.update(kwargs)
                    for k, v in kwargs.items():
                        setattr(entry, k, v)

            entry = DummyEntry()
            hass = types.SimpleNamespace(config_entries=DummyConfigEntries([entry]))

            result = await init_mod.async_migrate_entry(hass, entry)

            self.assertTrue(result)
            self.assertEqual(entry.version, 1)
            self.assertEqual(entry.minor_version, 2)
            self.assertEqual(entry.unique_id, "76561198000000001")
            self.assertEqual(
                entry.data,
                {"steam_id": "76561198000000001", "api_key": "DUMMY_KEY_VALUE"},
            )
        finally:
            for k, old in saved.items():
                if old is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = old


if __name__ == "__main__":
    unittest.main()
