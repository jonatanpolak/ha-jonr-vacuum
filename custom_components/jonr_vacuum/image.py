"""Image platform for optional Jonr P20 Pro Xiaomi Cloud map rendering."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JonrConfigEntry
from .coordinator import JonrDataUpdateCoordinator
from .entity import JonrEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JonrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Register map image entity when Xiaomi Cloud credentials are configured."""
    coordinator = entry.runtime_data.coordinator
    if coordinator.cloud_client is not None:
        async_add_entities([JonrMapImageEntity(hass, coordinator)])


class JonrMapImageEntity(JonrEntity, ImageEntity):
    """Render decoded XTL floor plan as a PNG image entity."""

    _attr_translation_key = "map"
    _attr_content_type = "image/png"

    def __init__(
        self, hass: HomeAssistant, coordinator: JonrDataUpdateCoordinator
    ) -> None:
        JonrEntity.__init__(self, coordinator, "map")
        ImageEntity.__init__(self, hass)

    @property
    def image_last_updated(self) -> datetime | None:
        """Return timestamp of the latest decoded map image."""
        return self.coordinator.map_updated_at

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose decoded room list and dimensions."""
        parsed = self.coordinator.parsed_map
        if parsed is None:
            return {"rooms": self.coordinator.last_known_rooms}
        return {
            "map_name": parsed.map_name,
            "width": parsed.width,
            "height": parsed.height,
            "rooms": {r.room_id: r.name for r in parsed.rooms},
        }

    async def async_image(self) -> bytes | None:
        """Return rendered PNG bytes."""
        return self.coordinator.map_png
