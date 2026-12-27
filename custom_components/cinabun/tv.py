"""Opens Cinabun on the LG TV with launch params, through Home Assistant's webOS integration."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from .const import CONF_TV_ENTITY, DOMAIN, WEBOS_APP_ID
from .coordinator import CinabunConfigEntry


@dataclass(frozen=True)
class Launch:
    """
    What a media content id asks the TV app to do. The ids are:
    `watch:<id>` resume a Recent or Continue watching item,
    `title:<movie|series>:<imdb id>` open a title's page,
    `search:<text>` search.
    """

    params: dict[str, str]

    @classmethod
    def parse(cls, media_id: str) -> Launch:
        kind, _, rest = media_id.partition(":")
        if kind == "watch" and rest:
            return cls({"play": rest})
        if kind == "title":
            media_type, _, title_id = rest.partition(":")
            if media_type in ("movie", "series") and title_id:
                return cls({"title": title_id, "type": media_type})
        if kind == "search" and rest:
            return cls({"q": rest})
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="unknown_media", translation_placeholders={"id": media_id}
        )


async def launch(hass: HomeAssistant, entry: CinabunConfigEntry, what: Launch) -> None:
    tv = entry.options.get(CONF_TV_ENTITY)
    if not tv:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_tv")
    await hass.services.async_call(
        "webostv",
        "command",
        {
            "entity_id": tv,
            "command": "system.launcher/launch",
            "payload": {"id": WEBOS_APP_ID, "params": what.params},
        },
        blocking=True,
    )
