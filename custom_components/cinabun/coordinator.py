"""Refreshes what's playing, Continue watching and the Library, and upcoming episodes."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .api import CinabunApi
from .const import ACTIVITY_INTERVAL, DOMAIN, MAX_SHOWS, SENDS_INTERVAL, UPCOMING_DAYS, UPCOMING_INTERVAL
from .models import Activity, Episode, Send, new_sends, upcoming_episodes

_LOGGER = logging.getLogger(__name__)


@dataclass
class CinabunData:
    """Stored on the config entry as runtime_data."""

    api: CinabunApi
    activity: ActivityCoordinator
    upcoming: UpcomingCoordinator
    sends: SendsCoordinator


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


class SendsCoordinator(DataUpdateCoordinator[list[Send]]):
    """
    Titles sent with "Send to Home Assistant", every 5 seconds. `data` holds only the sends
    that are new since the last refresh; ones there at startup count as already seen.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: CinabunApi) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} sends", update_interval=SENDS_INTERVAL)
        self.api = api
        self._seen: set[str] | None = None

    async def _async_update_data(self) -> list[Send]:
        sends = await self.api.sends()
        ids = {s.id for s in sends}
        fresh = [] if self._seen is None else new_sends(sends, self._seen)
        # The API lists ten minutes of sends, so ids older than that can be forgotten.
        self._seen = ids
        return fresh
