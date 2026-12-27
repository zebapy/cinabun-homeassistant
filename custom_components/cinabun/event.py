"""`event.cinabun_sent`: fires when someone picks "Send to Home Assistant" on a title in Cinabun."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import CinabunConfigEntry, SendsCoordinator
from .entity import device_info

SENT = "sent"


async def async_setup_entry(
    hass: HomeAssistant, entry: CinabunConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([SentEvent(entry)])


class SentEvent(CoordinatorEntity[SendsCoordinator], EventEntity):
    """
    Each send fires once, with the title and a `media_content_id` that
    `media_player.play_media` on the Cinabun player resumes on the TV.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "sent"

    def __init__(self, entry: CinabunConfigEntry) -> None:
        super().__init__(entry.runtime_data.sends)
        self._attr_event_types = [SENT]
        self._attr_unique_id = f"{entry.entry_id}_sent"
        self._attr_device_info = device_info(entry)

    @callback
    def _handle_coordinator_update(self) -> None:
        for send in self.coordinator.data or []:
            self._trigger_event(SENT, send.as_event())
        self.async_write_ha_state()
