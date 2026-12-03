"""Number platform for Jonr Vacuum."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JonrConfigEntry
from .coordinator import JonrDataUpdateCoordinator
from .entity import JonrEntity
from .spec import JonrAction


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JonrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Jonr number entities."""
    async_add_entities([JonrVoiceVolumeNumber(entry.runtime_data.coordinator)])


class JonrVoiceVolumeNumber(JonrEntity, NumberEntity):
    """Speaker prompt volume control (0-100%)."""

    _attr_translation_key = "voice_volume"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 5
    _attr_mode = NumberMode.SLIDER
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: JonrDataUpdateCoordinator) -> None:
        super().__init__(coordinator, "voice_volume")

    @property
    def native_value(self) -> float:
        """Return current prompt volume."""
        return float(self.vacuum_state.volume)

    async def async_set_native_value(self, value: float) -> None:
        """Set voice prompt volume."""
        await self.coordinator.async_call_action(
            JonrAction.SET_VOLUME, [max(0, min(100, int(round(value))))]
        )
