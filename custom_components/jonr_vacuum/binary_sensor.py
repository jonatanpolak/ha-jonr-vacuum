"""Binary sensor platform for Jonr Vacuum."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JonrConfigEntry
from .coordinator import JonrDataUpdateCoordinator
from .entity import JonrEntity
from .spec import JonrState


@dataclass(frozen=True, kw_only=True)
class JonrBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describe a Jonr binary sensor entity."""

    is_on_fn: Callable[[JonrState], bool]


BINARY_SENSOR_DESCRIPTIONS: tuple[JonrBinarySensorEntityDescription, ...] = (
    JonrBinarySensorEntityDescription(
        key="problem",
        translation_key="problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda st: st.has_problem,
    ),
    JonrBinarySensorEntityDescription(
        key="maintenance_needed",
        translation_key="maintenance_needed",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda st: st.needs_maintenance,
    ),
    JonrBinarySensorEntityDescription(
        key="clean_water_problem",
        translation_key="clean_water_problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda st: st.clean_water_cistern != "normal",
    ),
    JonrBinarySensorEntityDescription(
        key="drain_tank_problem",
        translation_key="drain_tank_problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda st: st.drain_cistern != "normal",
    ),
    JonrBinarySensorEntityDescription(
        key="dust_bag_problem",
        translation_key="dust_bag_problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda st: st.dust_bag != "normal",
    ),
    JonrBinarySensorEntityDescription(
        key="mop_tray_problem",
        translation_key="mop_tray_problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda st: st.mop_clean_tank != "normal",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JonrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Jonr binary sensor entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        JonrBinarySensorEntity(coordinator, desc)
        for desc in BINARY_SENSOR_DESCRIPTIONS
    )


class JonrBinarySensorEntity(JonrEntity, BinarySensorEntity):
    """Binary sensor for Jonr robot/dock fault and tank conditions."""

    entity_description: JonrBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: JonrDataUpdateCoordinator,
        description: JonrBinarySensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        """Return True if condition is active."""
        return self.entity_description.is_on_fn(self.vacuum_state)
