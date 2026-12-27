"""Talks to the Cinabun API (with an API key) and to Cinemeta (public)."""

from __future__ import annotations

from typing import Any, Literal
from urllib.parse import quote

from aiohttp import ClientResponse, ClientSession
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import CINEMETA_URL
from .models import Activity, FollowedShow, LibraryItem, Send, WatchItem

# 401: the key is wrong or was revoked. 403: the account isn't on Pro.
REFUSED = (401, 403)

KeyCheck = Literal["ok", "invalid_auth", "cannot_connect"]


async def _json(resp: ClientResponse) -> Any:
    """
    Raises what Home Assistant expects: a refused key asks the user to re-enter it,
    anything else marks the refresh failed (and the entities unavailable) until the next one.
    """
    if resp.status in REFUSED:
        body = await resp.json(content_type=None)
        raise ConfigEntryAuthFailed(body.get("message", "Cinabun refused the API key."))
    if resp.status != 200:
        raise UpdateFailed(f"Cinabun answered {resp.status} for {resp.url.path}")
    return await resp.json(content_type=None)


class CinabunApi:
    """Every read the integration makes."""

    def __init__(self, session: ClientSession, url: str, api_key: str) -> None:
        self._session = session
        self._url = url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {api_key}"}

    async def _get(self, path: str) -> Any:
        async with self._session.get(f"{self._url}{path}", headers=self._headers) as resp:
            return await _json(resp)

    async def check_key(self) -> KeyCheck:
        """For the setup form: whether the server is there and takes this key."""
        async with self._session.get(f"{self._url}/api/watch/recent?limit=1", headers=self._headers) as resp:
            if resp.status in REFUSED:
                return "invalid_auth"
            return "ok" if resp.status == 200 else "cannot_connect"

    async def recent(self, limit: int = 10) -> list[WatchItem]:
        data = await self._get(f"/api/watch/recent?limit={limit}&finished=include")
        return [WatchItem.from_api(i) for i in data["items"]]

    async def continue_watching(self) -> list[WatchItem]:
        data = await self._get("/api/watch/continue")
        return [WatchItem.from_api(i) for i in data["items"]]

    async def library(self) -> list[LibraryItem]:
        data = await self._get("/api/library")
        return [LibraryItem.from_api(i) for i in data["items"]]

    async def followed_shows(self) -> list[FollowedShow]:
        data = await self._get("/api/shows/followed")
        return [FollowedShow.from_api(s) for s in data["shows"]]

    async def sends(self) -> list[Send]:
        data = await self._get("/api/home-assistant/sends")
        return [Send.from_api(s) for s in data["sends"]]

    async def activity(self) -> Activity:
        return Activity(
            recent=await self.recent(),
            continue_watching=await self.continue_watching(),
            library=await self.library(),
        )

    # Cinemeta: the catalog the app falls back on. Public, so no key.

    async def _cinemeta(self, path: str) -> Any:
        async with self._session.get(f"{CINEMETA_URL}{path}") as resp:
            if resp.status != 200:
                raise UpdateFailed(f"Cinemeta answered {resp.status} for {path}")
            return await resp.json(content_type=None)

    async def catalog(self, media_type: str, catalog_id: str = "top") -> list[dict[str, Any]]:
        data = await self._cinemeta(f"/catalog/{media_type}/{catalog_id}.json")
        return data.get("metas", [])

    async def search(self, media_type: str, query: str) -> list[dict[str, Any]]:
        data = await self._cinemeta(f"/catalog/{media_type}/top/search={quote(query, safe='')}.json")
        return data.get("metas", [])

    async def meta(self, media_type: str, title_id: str) -> dict[str, Any] | None:
        data = await self._cinemeta(f"/meta/{media_type}/{quote(title_id, safe='')}.json")
        return data.get("meta")
