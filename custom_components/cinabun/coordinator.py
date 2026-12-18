"""Refreshes what's playing, Continue watching and the Library, and upcoming episodes."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .api import CinabunApi
from .const import ACTIVITY_INTERVAL, DOMAIN, MAX_SHOWS, UPCOMING_DAYS, UPCOMING_INTERVAL
from .models import Activity, Episode, upcoming_episodes

_LOGGER = logging.getLogger(__name__)


@dataclass
class CinabunData:
    """Stored on the config entry as runtime_data."""

    api: CinabunApi
    activity: ActivityCoordinator
    upcoming: UpcomingCoordinator


type CinabunConfigEntry = ConfigEntry[CinabunData]


class ActivityCoordinator(DataUpdateCoordinator[Activity]):
    """Recent, Continue watching and the Library, every 30 seconds."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: CinabunApi) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} activity", update_interval=ACTIVITY_INTERVAL
        )
        self.api = api

    async def _async_update_data(self) -> Activity:
        return await self.api.activity()


class UpcomingCoordinator(DataUpdateCoordinator[list[Episode]]):
    """Episodes of followed shows coming out in the next two weeks, a few times a day."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: CinabunApi) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} upcoming", update_interval=UPCOMING_INTERVAL
        )
        self.api = api

    async def _async_update_data(self) -> list[Episode]:
        shows = (await self.api.followed_shows())[:MAX_SHOWS]
        metas = {show.id: await self.api.meta("series", show.id) for show in shows}
        return upcoming_episodes(shows, {k: v for k, v in metas.items() if v}, dt_util.utcnow(), UPCOMING_DAYS)
