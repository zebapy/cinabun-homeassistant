"""The Cinabun integration: what you're watching, your Library and upcoming episodes, and play on the TV."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.const import CONF_API_KEY, CONF_URL, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import CinabunApi
from .const import DOMAIN
from .coordinator import ActivityCoordinator, CinabunConfigEntry, CinabunData, SendsCoordinator, UpcomingCoordinator
from .tv import Launch, launch

PLATFORMS = [Platform.EVENT, Platform.MEDIA_PLAYER, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

ATTR_CONFIG_ENTRY = "config_entry_id"
SEARCH_SCHEMA = vol.Schema({vol.Required("query"): cv.string, vol.Optional(ATTR_CONFIG_ENTRY): cv.string})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def search(call: ServiceCall) -> None:
        """Opens Cinabun's search on the TV, e.g. from a text box on a dashboard."""
        entry = _entry_for(hass, call.data.get(ATTR_CONFIG_ENTRY))
        await launch(hass, entry, Launch({"q": call.data["query"]}))

    hass.services.async_register(DOMAIN, "search", search, schema=SEARCH_SCHEMA)
    return True


def _entry_for(hass: HomeAssistant, entry_id: str | None) -> CinabunConfigEntry:
    """The entry named, or the only one when there's one."""
    loaded = hass.config_entries.async_loaded_entries(DOMAIN)
    matches = [e for e in loaded if entry_id in (None, e.entry_id)]
    if len(matches) != 1:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="pick_entry")
    return matches[0]


async def async_setup_entry(hass: HomeAssistant, entry: CinabunConfigEntry) -> bool:
    api = CinabunApi(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_API_KEY])
    activity = ActivityCoordinator(hass, entry, api)
    upcoming = UpcomingCoordinator(hass, entry, api)
    await activity.async_config_entry_first_refresh()
    await upcoming.async_config_entry_first_refresh()
    sends = SendsCoordinator(hass, entry, api)
    # Not a first refresh: a server without sends yet shouldn't stop the rest from loading.
    await sends.async_refresh()
    entry.runtime_data = CinabunData(api=api, activity=activity, upcoming=upcoming, sends=sends)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CinabunConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
