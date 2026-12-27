"""What every Cinabun entity shares: one device per API key."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import DOMAIN
from .coordinator import CinabunConfigEntry


def device_info(entry: CinabunConfigEntry) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Cinabun",
        entry_type=DeviceEntryType.SERVICE,
        configuration_url=entry.data["url"],
    )
