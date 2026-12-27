"""
A media player for the profile: what's playing (from the progress the player saves), a media
browser over Continue watching, the Library, upcoming episodes and Cinemeta's catalogs, and
search. Playing anything opens it in Cinabun on the TV.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    BrowseMedia,
    MediaClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    SearchMedia,
    SearchMediaQuery,
)
from homeassistant.components.media_player.errors import BrowseError
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import PLAYING_WITHIN
from .coordinator import ActivityCoordinator, CinabunConfigEntry
from .entity import device_info
from .models import Episode, LibraryItem, WatchItem, now_playing
from .tv import Launch, launch

ROOT = "root"

# Cinemeta catalogs shown in the browser: (id, media type, catalog, title).
CATALOGS = (
    ("popular_movies", "movie", "top", "Popular movies"),
    ("popular_series", "series", "top", "Popular series"),
    ("top_rated_movies", "movie", "imdbRating", "Top rated movies"),
    ("top_rated_series", "series", "imdbRating", "Top rated series"),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CinabunConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([CinabunPlayer(entry)])


def _folder(media_id: str, title: str, children: list[BrowseMedia] | None = None) -> BrowseMedia:
    return BrowseMedia(
        media_class=MediaClass.DIRECTORY,
        media_content_id=media_id,
        media_content_type=MediaType.VIDEO,
        title=title,
        can_play=False,
        can_expand=True,
        children=children,
        children_media_class=MediaClass.VIDEO,
    )


def _playable(media_id: str, title: str, media_class: MediaClass, thumbnail: str | None) -> BrowseMedia:
    return BrowseMedia(
        media_class=media_class,
        media_content_id=media_id,
        media_content_type=MediaType.VIDEO,
        title=title,
        can_play=True,
        can_expand=False,
        thumbnail=thumbnail,
    )


def _class_of(media_type: str | None) -> MediaClass:
    return MediaClass.TV_SHOW if media_type == "series" else MediaClass.MOVIE


def _watch_item(item: WatchItem) -> BrowseMedia:
    # Progress imported from Trakt has no stream yet, so it opens the title to pick one.
    media_id = f"watch:{item.id}" if item.has_stream else f"title:{item.type}:{item.title_id}"
    media_class = MediaClass.EPISODE if item.type == "series" else MediaClass.MOVIE
    return _playable(media_id, f"{item.title} · {item.percent}%", media_class, item.poster)


def _library_item(item: LibraryItem) -> BrowseMedia:
    return _playable(f"title:{item.type}:{item.id}", item.name, _class_of(item.type), item.poster)


def _episode(ep: Episode) -> BrowseMedia:
    when = dt_util.as_local(ep.released).strftime("%a %b %-d")
    return _playable(f"title:series:{ep.show_id}", f"{ep.label} · {when}", MediaClass.EPISODE, ep.poster)


def _meta(meta: dict[str, Any]) -> BrowseMedia:
    return _playable(f"title:{meta['type']}:{meta['id']}", meta["name"], _class_of(meta["type"]), meta.get("poster"))


class CinabunPlayer(CoordinatorEntity[ActivityCoordinator], MediaPlayerEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_media_content_type = MediaType.VIDEO
    _attr_supported_features = (
        MediaPlayerEntityFeature.BROWSE_MEDIA
        | MediaPlayerEntityFeature.PLAY_MEDIA
        | MediaPlayerEntityFeature.SEARCH_MEDIA
    )

    def __init__(self, entry: CinabunConfigEntry) -> None:
        super().__init__(entry.runtime_data.activity)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_player"
        self._attr_device_info = device_info(entry)

    @property
    def _playing(self) -> WatchItem | None:
        return now_playing(self.coordinator.data.recent, dt_util.utcnow(), PLAYING_WITHIN)

    @property
    def state(self) -> MediaPlayerState:
        return MediaPlayerState.PLAYING if self._playing else MediaPlayerState.IDLE

    @property
    def media_title(self) -> str | None:
        return self._playing.title if self._playing else None

    @property
    def media_image_url(self) -> str | None:
        return self._playing.poster if self._playing else None

    @property
    def media_image_remotely_accessible(self) -> bool:
        return True

    @property
    def media_duration(self) -> int | None:
        return self._playing.duration if self._playing else None

    @property
    def media_position(self) -> int | None:
        return self._playing.position if self._playing else None

    @property
    def media_position_updated_at(self):
        return self._playing.updated_at if self._playing else None

    @property
    def media_content_id(self) -> str | None:
        return f"watch:{self._playing.id}" if self._playing else None

    async def async_play_media(self, media_type: MediaType | str, media_id: str, **kwargs: Any) -> None:
        await launch(self.hass, self._entry, Launch.parse(media_id))

    async def async_browse_media(
        self, media_content_type: MediaType | str | None = None, media_content_id: str | None = None
    ) -> BrowseMedia:
        media_id = media_content_id or ROOT
        activity = self.coordinator.data
        if media_id == ROOT:
            folders = [
                _folder("continue", "Continue watching"),
                _folder("library", "Library"),
                _folder("upcoming", "Upcoming episodes"),
                *(_folder(f"catalog:{key}", title) for key, _, _, title in CATALOGS),
            ]
            return _folder(ROOT, "Cinabun", folders)
        if media_id == "continue":
            return _folder(media_id, "Continue watching", [_watch_item(i) for i in activity.continue_watching])
        if media_id == "library":
            return _folder(media_id, "Library", [_library_item(i) for i in activity.library])
        if media_id == "upcoming":
            episodes = self._entry.runtime_data.upcoming.data
            return _folder(media_id, "Upcoming episodes", [_episode(e) for e in episodes])
        for key, media_type, catalog, title in CATALOGS:
            if media_id == f"catalog:{key}":
                metas = await self._entry.runtime_data.api.catalog(media_type, catalog)
                return _folder(media_id, title, [_meta(m) for m in metas])
        raise BrowseError(f"Cinabun has no folder {media_id}")

    async def async_search_media(self, query: SearchMediaQuery) -> SearchMedia:
        """Movies and series from Cinemeta, as the app's search falls back on."""
        api = self._entry.runtime_data.api
        movies = await api.search("movie", query.search_query)
        series = await api.search("series", query.search_query)
        return SearchMedia(result=[_meta(m) for m in [*movies, *series]])
