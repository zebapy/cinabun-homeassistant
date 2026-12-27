"""Sensors: the latest thing played, Continue watching, the Library and the next episode."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .coordinator import CinabunConfigEntry
from .entity import device_info
from .models import Activity, Episode


@dataclass(frozen=True, kw_only=True)
class ActivitySensorDescription(SensorEntityDescription):
    value: Callable[[Activity], str | int | None]
    attributes: Callable[[Activity], dict[str, Any]]


ACTIVITY_SENSORS = (
    ActivitySensorDescription(
        key="latest",
        translation_key="latest",
        icon="mdi:history",
        value=lambda a: a.recent[0].title if a.recent else None,
        attributes=lambda a: a.recent[0].as_attribute() if a.recent else {},
    ),
    ActivitySensorDescription(
        key="continue_watching",
        translation_key="continue_watching",
        icon="mdi:play-pause",
        native_unit_of_measurement="titles",
        value=lambda a: len(a.continue_watching),
        attributes=lambda a: {"items": [i.as_attribute() for i in a.continue_watching]},
    ),
    ActivitySensorDescription(
        key="library",
        translation_key="library",
        icon="mdi:bookmark-multiple",
        native_unit_of_measurement="titles",
        value=lambda a: len(a.library),
        attributes=lambda a: {"items": [i.as_attribute() for i in a.library]},
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CinabunConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    data = entry.runtime_data
    async_add_entities([ActivitySensor(entry, data.activity, d) for d in ACTIVITY_SENSORS])
    async_add_entities([NextEpisodeSensor(entry, data.upcoming)])


class ActivitySensor(CoordinatorEntity[DataUpdateCoordinator[Activity]], SensorEntity):
    _attr_has_entity_name = True
    entity_description: ActivitySensorDescription

    def __init__(self, entry: CinabunConfigEntry, coordinator, description: ActivitySensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = device_info(entry)

    @property
    def native_value(self) -> str | int | None:
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.entity_description.attributes(self.coordinator.data)


class NextEpisodeSensor(CoordinatorEntity[DataUpdateCoordinator[list[Episode]]], SensorEntity):
    """When the next episode of a followed show comes out, with the next two weeks in `episodes`."""

    _attr_has_entity_name = True
    _attr_translation_key = "next_episode"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:calendar-star"

    def __init__(self, entry: CinabunConfigEntry, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_next_episode"
        self._attr_device_info = device_info(entry)

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.data[0].released if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        episodes = self.coordinator.data
        return {
            "episode": episodes[0].label if episodes else None,
            "episodes": [e.as_attribute() for e in episodes],
        }
