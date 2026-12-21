"""Config flow, reauth, reconfigure, and options flow for Steam Dashboard."""
from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_API_KEY,
    CONF_INCLUDE_FREE_GAMES,
    CONF_SCAN_INTERVAL,
    CONF_STEAM_ID,
    DEFAULT_INCLUDE_FREE_GAMES,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    STEAM_API_KEY_URL,
)
from .steam_api import (
    SteamAPIClient,
    SteamAPIError,
    SteamAuthError,
    SteamNotFoundError,
    extract_steam_identifier,
)

_LOGGER = logging.getLogger(__name__)

_API_KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
_STEAM_ID_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT))

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_STEAM_ID): _STEAM_ID_SELECTOR,
        vol.Required(CONF_API_KEY): _API_KEY_SELECTOR,
    }
)

REAUTH_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_API_KEY): _API_KEY_SELECTOR,
    }
)

RECONFIGURE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_STEAM_ID): _STEAM_ID_SELECTOR,
        vol.Optional(CONF_API_KEY): _API_KEY_SELECTOR,
    }
)

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): NumberSelector(
            NumberSelectorConfig(
                min=MIN_SCAN_INTERVAL,
                max=MAX_SCAN_INTERVAL,
                step=30,
                unit_of_measurement="s",
                mode=NumberSelectorMode.BOX,
            )
        ),
        vol.Required(
            CONF_INCLUDE_FREE_GAMES, default=DEFAULT_INCLUDE_FREE_GAMES
        ): BooleanSelector(),
    }
)


async def _validate_and_resolve(
    hass: HomeAssistant, raw_steam_id: str, raw_api_key: str
) -> dict[str, str]:
    """Validate Steam credentials and resolve vanity URLs to a 17-digit SteamID64."""
    api_key = raw_api_key.strip()
    if not api_key:
        raise SteamAuthError("API key is empty")

    steam_id, vanity_name = extract_steam_identifier(raw_steam_id)
    if steam_id is None and vanity_name is None:
        raise ValueError("invalid_steam_id")

    session = async_get_clientsession(hass)

    if steam_id is None and vanity_name is not None:
        resolver_client = SteamAPIClient(api_key, "", session)
        steam_id = await resolver_client.resolve_vanity_url(vanity_name)

    assert steam_id is not None
    client = SteamAPIClient(api_key, steam_id, session)
    profile = await client.validate_credentials()
    return {
        "steam_id": profile["steam_id"],
        "api_key": api_key,
        "personaname": profile["personaname"],
        "title": f"Steam ({profile['personaname']})",
    }


class SteamDashboardConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Steam Dashboard."""

    VERSION = 1
    MINOR_VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> SteamDashboardOptionsFlow:
        """Return the options flow handler."""
        return SteamDashboardOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                info = await _validate_and_resolve(
                    self.hass,
                    user_input[CONF_STEAM_ID],
                    user_input[CONF_API_KEY],
                )
            except ValueError:
                errors["base"] = "invalid_steam_id"
            except SteamAuthError:
                errors["base"] = "invalid_auth"
            except SteamNotFoundError:
                errors["base"] = "steam_id_not_found"
            except SteamAPIError:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected error during Steam Dashboard setup")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(info["steam_id"])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=info["title"],
                    data={
                        CONF_STEAM_ID: info["steam_id"],
                        CONF_API_KEY: info["api_key"],
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            description_placeholders={"api_key_url": STEAM_API_KEY_URL},
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauthentication when the Steam Web API key is rejected."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm and validate a new Steam Web API key."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()
        steam_id = reauth_entry.data[CONF_STEAM_ID]

        if user_input is not None:
            try:
                info = await _validate_and_resolve(
                    self.hass,
                    steam_id,
                    user_input[CONF_API_KEY],
                )
            except SteamAuthError:
                errors["base"] = "invalid_auth"
            except SteamAPIError:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected error during Steam Dashboard reauth")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data_updates={CONF_API_KEY: info["api_key"]},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            description_placeholders={"steam_id": steam_id},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow updating Steam ID or API key without removing the integration."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()

        if user_input is not None:
            raw_api_key = user_input.get(CONF_API_KEY) or reconfigure_entry.data[CONF_API_KEY]
            try:
                info = await _validate_and_resolve(
                    self.hass,
                    user_input[CONF_STEAM_ID],
                    raw_api_key,
                )
            except ValueError:
                errors["base"] = "invalid_steam_id"
            except SteamAuthError:
                errors["base"] = "invalid_auth"
            except SteamNotFoundError:
                errors["base"] = "steam_id_not_found"
            except SteamAPIError:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected error during Steam Dashboard reconfigure")
                errors["base"] = "unknown"
            else:
                if info["steam_id"] != reconfigure_entry.unique_id:
                    await self.async_set_unique_id(info["steam_id"])
                    self._abort_if_unique_id_configured()

                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    title=info["title"],
                    unique_id=info["steam_id"],
                    data_updates={
                        CONF_STEAM_ID: info["steam_id"],
                        CONF_API_KEY: info["api_key"],
                    },
                )

        suggested_values = {
            CONF_STEAM_ID: (
                user_input[CONF_STEAM_ID]
                if user_input and CONF_STEAM_ID in user_input
                else reconfigure_entry.data[CONF_STEAM_ID]
            )
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                RECONFIGURE_SCHEMA, suggested_values
            ),
            errors=errors,
        )


class SteamDashboardOptionsFlow(OptionsFlowWithReload):
    """Handle Steam Dashboard options with automatic reload."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the integration options."""
        if user_input is not None:
            return self.async_create_entry(
                data={
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                    CONF_INCLUDE_FREE_GAMES: bool(user_input[CONF_INCLUDE_FREE_GAMES]),
                }
            )

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )
