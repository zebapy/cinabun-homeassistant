"""Shapes of the Cinabun API's answers, and the logic that needs no Home Assistant."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any


def _parse_time(value: str | None) -> datetime | None:
    """ISO 8601 with a trailing Z, as the API and Cinemeta send it."""
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@dataclass(frozen=True)
class WatchItem:
    """One video in Recent or Continue watching."""

    id: str
    title: str
    poster: str | None
    position: int
    duration: int
    percent: int
    updated_at: datetime
    web_url: str
    title_id: str | None = None
    type: str | None = None
    video_id: str | None = None
    has_stream: bool = True

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> WatchItem:
        return cls(
            id=raw["id"],
            title=raw["title"],
            poster=raw.get("poster"),
            position=raw["position"],
            duration=raw["duration"],
            percent=raw["percent"],
            updated_at=_parse_time(raw["updatedAt"]),
            web_url=raw["webUrl"],
            title_id=raw.get("titleId"),
            type=raw.get("type"),
            video_id=raw.get("videoId"),
            has_stream=raw.get("hasStream", True),
        )

    def as_attribute(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "poster": self.poster,
            "percent": self.percent,
            "position": self.position,
            "duration": self.duration,
            "title_id": self.title_id,
            "type": self.type,
            "web_url": self.web_url,
            "updated_at": self.updated_at.isoformat(),
        }


@dataclass(frozen=True)
class LibraryItem:
    """A title saved to the Library (the watchlist)."""

    id: str
    type: str
    name: str
    poster: str | None
    percent: int | None

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> LibraryItem:
        progress = raw.get("progress")
        return cls(
            id=raw["id"],
            type=raw["type"],
            name=raw["name"],
            poster=raw.get("poster"),
            percent=progress["percent"] if progress else None,
        )

    def as_attribute(self) -> dict[str, Any]:
        return {"id": self.id, "type": self.type, "name": self.name, "poster": self.poster, "percent": self.percent}


@dataclass(frozen=True)
class FollowedShow:
    """A series saved or started, with the episode ids already watched."""

    id: str
    name: str
    poster: str | None
    watched: frozenset[str]

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> FollowedShow:
        return cls(id=raw["id"], name=raw["name"], poster=raw.get("poster"), watched=frozenset(raw["watched"]))


@dataclass(frozen=True)
class Episode:
    """An episode of a followed show that comes out soon, or came out and isn't watched."""

    show_id: str
    show_name: str
    poster: str | None
    video_id: str
    season: int
    episode: int
    name: str
    released: datetime

    @property
    def label(self) -> str:
        return f"{self.show_name} S{self.season} E{self.episode}"

    def as_attribute(self) -> dict[str, Any]:
        return {
            "show_id": self.show_id,
            "show": self.show_name,
            "poster": self.poster,
            "video_id": self.video_id,
            "season": self.season,
            "episode": self.episode,
            "name": self.name,
            "released": self.released.isoformat(),
        }


@dataclass(frozen=True)
class Send:
    """A title someone sent with "Send to Home Assistant" in the app."""

    id: str
    sent_at: datetime
    item: WatchItem

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> Send:
        return cls(id=raw["id"], sent_at=_parse_time(raw["sentAt"]), item=WatchItem.from_api(raw["item"]))

    def as_event(self) -> dict[str, Any]:
        """The event's data: enough to play it (`media_content_id`) or to show it."""
        return {
            "media_content_id": f"watch:{self.item.id}",
            "watch_id": self.item.id,
            "title": self.item.title,
            "poster": self.item.poster,
            "type": self.item.type,
            "title_id": self.item.title_id,
            "video_id": self.item.video_id,
            "position": self.item.position,
            "sent_at": self.sent_at.isoformat(),
        }


def new_sends(sends: list[Send], seen: set[str]) -> list[Send]:
    """Sends not acted on yet, oldest first, so two quick sends play in the order they were sent."""
    return sorted((s for s in sends if s.id not in seen), key=lambda s: s.sent_at)


@dataclass
class Activity:
    """What the integration refreshes every half minute."""

    recent: list[WatchItem] = field(default_factory=list)
    continue_watching: list[WatchItem] = field(default_factory=list)
    library: list[LibraryItem] = field(default_factory=list)


def now_playing(recent: list[WatchItem], now: datetime, within: timedelta) -> WatchItem | None:
    """The newest video, if the player saved its progress within `within` (it saves every 15s)."""
    if not recent:
        return None
    latest = recent[0]
    return latest if now - latest.updated_at <= within else None


def upcoming_episodes(
    shows: list[FollowedShow], metas: dict[str, dict[str, Any]], now: datetime, days: int
) -> list[Episode]:
    """
    Episodes of followed shows released between now and `days` from now, soonest first.
    Specials (season 0) and episodes without a release date are left out.
    """
    until = now + timedelta(days=days)
    found: list[Episode] = []
    for show in shows:
        meta = metas.get(show.id)
        if not meta:
            continue
        for video in meta.get("videos", []):
            released = _parse_time(video.get("released"))
            season = video.get("season") or 0
            if released is None or season == 0 or not now <= released <= until:
                continue
            found.append(
                Episode(
                    show_id=show.id,
                    show_name=meta.get("name") or show.name,
                    poster=show.poster or meta.get("poster"),
                    video_id=video["id"],
                    season=season,
                    episode=video.get("episode") or video.get("number") or 0,
                    name=video.get("name") or video.get("title") or "",
                    released=released,
                )
            )
    return sorted(found, key=lambda e: e.released)
