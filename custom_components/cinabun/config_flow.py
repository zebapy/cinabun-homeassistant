"""Setup form: server, API key, and the TV that plays things."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
from typing import Any

import voluptuous as vol
from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

from .api import CinabunApi, KeyCheck
from .const import CONF_TV_ENTITY, DEFAULT_URL, DOMAIN

TV_SELECTOR = EntitySelector(EntitySelectorConfig(domain="media_player", integration="webostv"))


def _key_id(url: str, api_key: str) -> str:
    """Stops the same key being added twice, without storing the key in the id."""
    return sha256(f"{url.rstrip('/')}|{api_key}".encode()).hexdigest()[:16]


class CinabunConfigFlow(ConfigFlow, domain=DOMAIN):
    """Asks for the server and an API key from Settings → API keys."""

    VERSION = 1

    async def _check(self, url: str, api_key: str) -> KeyCheck:
        api = CinabunApi(async_get_clientsession(self.hass), url, api_key)
        # The one place an exception is caught: a server that can't be reached is an answer for the form.
        try:
            return await api.check_key()
        except ClientError:
            return "cannot_connect"

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            check = await self._check(user_input[CONF_URL], user_input[CONF_API_KEY])
            if check == "ok":
                await self.async_set_unique_id(_key_id(user_input[CONF_URL], user_input[CONF_API_KEY]))
                self._abort_if_unique_id_configured()
                data = {CONF_URL: user_input[CONF_URL].rstrip("/"), CONF_API_KEY: user_input[CONF_API_KEY]}
                options = {CONF_TV_ENTITY: user_input[CONF_TV_ENTITY]} if user_input.get(CONF_TV_ENTITY) else {}
                return self.async_create_entry(title="Cinabun", data=data, options=options)
            errors["base"] = check

        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=DEFAULT_URL): str,
                vol.Required(CONF_API_KEY): str,
                vol.Optional(CONF_TV_ENTITY): TV_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=self.add_suggested_values_to_schema(schema, user_input), errors=errors
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The key was revoked, or the account left Pro: ask for a new key."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            check = await self._check(entry.data[CONF_URL], user_input[CONF_API_KEY])
            if check == "ok":
                return self.async_update_reload_and_abort(entry, data_updates={CONF_API_KEY: user_input[CONF_API_KEY]})
            errors["base"] = check
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> CinabunOptionsFlow:
        return CinabunOptionsFlow()


class CinabunOptionsFlow(OptionsFlowWithReload):
    """Pick or change the TV."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        schema = vol.Schema({vol.Optional(CONF_TV_ENTITY): TV_SELECTOR})
        return self.async_show_form(
            step_id="init", data_schema=self.add_suggested_values_to_schema(schema, self.config_entry.options)
        )
