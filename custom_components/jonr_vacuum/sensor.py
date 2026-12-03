"""Sensor platform for Jonr Vacuum."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import json
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfArea,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JonrConfigEntry
from .coordinator import JonrDataUpdateCoordinator
from .entity import JonrEntity
from .spec import (
    CISTERN_STATUS_KEYS,
    CLEAN_TYPE_STATUS_KEYS,
    JonrState,
    RETURN_STATUS_KEYS,
    VACUUM_STATUS_KEYS,
    error_description,
    message_description,
)


@dataclass(frozen=True, kw_only=True)
class JonrSensorEntityDescription(SensorEntityDescription):
    """Describe a Jonr sensor entity."""

    value_fn: Callable[[JonrState], Any]
    attrs_fn: Callable[[JonrState], dict[str, Any]] | None = None


def _tank_options() -> list[str]:
    return list(CISTERN_STATUS_KEYS.values())


SENSOR_DESCRIPTIONS: tuple[JonrSensorEntityDescription, ...] = (
    JonrSensorEntityDescription(
        key="battery",
        translation_key="battery",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda st: st.battery_level,
    ),
    JonrSensorEntityDescription(
        key="detailed_status",
        translation_key="detailed_status",
        device_class=SensorDeviceClass.ENUM,
        options=list(VACUUM_STATUS_KEYS.values()),
        value_fn=lambda st: st.status_key,
    ),
    JonrSensorEntityDescription(
        key="clean_type_status",
        translation_key="clean_type_status",
        device_class=SensorDeviceClass.ENUM,
        options=list(CLEAN_TYPE_STATUS_KEYS.values()),
        value_fn=lambda st: st.clean_type_key,
    ),
    JonrSensorEntityDescription(
        key="return_status",
        translation_key="return_status",
        device_class=SensorDeviceClass.ENUM,
        options=list(RETURN_STATUS_KEYS.values()),
        value_fn=lambda st: st.return_status_key,
    ),
    JonrSensorEntityDescription(
        key="robot_station_activity",
        translation_key="robot_station_activity",
        value_fn=lambda st: st.robot_status_raw or "idle",
    ),
    JonrSensorEntityDescription(
        key="clean_time",
        translation_key="clean_time",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda st: st.clean_time_seconds,
    ),
    JonrSensorEntityDescription(
        key="clean_area",
        translation_key="clean_area",
        device_class=SensorDeviceClass.AREA,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfArea.SQUARE_METERS,
        value_fn=lambda st: st.clean_area_sqm,
    ),
    JonrSensorEntityDescription(
        key="total_clean_time",
        translation_key="total_clean_time",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.clean_time_total_seconds,
    ),
    JonrSensorEntityDescription(
        key="total_clean_area",
        translation_key="total_clean_area",
        device_class=SensorDeviceClass.AREA,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfArea.SQUARE_METERS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.clean_area_total_sqm,
    ),
    JonrSensorEntityDescription(
        key="total_clean_count",
        translation_key="total_clean_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.clean_count_total,
    ),
    JonrSensorEntityDescription(
        key="robot_error",
        translation_key="robot_error",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: error_description(st.robot_error_code, is_station=False),
        attrs_fn=lambda st: {"code": st.robot_error_code},
    ),
    JonrSensorEntityDescription(
        key="station_error",
        translation_key="station_error",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: error_description(st.station_error_code, is_station=True),
        attrs_fn=lambda st: {"code": st.station_error_code},
    ),
    JonrSensorEntityDescription(
        key="message",
        translation_key="message",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: message_description(st.message_code)[0],
        attrs_fn=lambda st: {
            "code": st.message_code,
            "category": message_description(st.message_code)[1],
        },
    ),
    JonrSensorEntityDescription(
        key="clean_water_cistern",
        translation_key="clean_water_cistern",
        device_class=SensorDeviceClass.ENUM,
        options=_tank_options(),
        value_fn=lambda st: st.clean_water_cistern,
    ),
    JonrSensorEntityDescription(
        key="drain_cistern",
        translation_key="drain_cistern",
        device_class=SensorDeviceClass.ENUM,
        options=_tank_options(),
        value_fn=lambda st: st.drain_cistern,
    ),
    JonrSensorEntityDescription(
        key="dust_bag",
        translation_key="dust_bag",
        device_class=SensorDeviceClass.ENUM,
        options=_tank_options(),
        value_fn=lambda st: st.dust_bag,
    ),
    JonrSensorEntityDescription(
        key="mop_clean_tank",
        translation_key="mop_clean_tank",
        device_class=SensorDeviceClass.ENUM,
        options=_tank_options(),
        value_fn=lambda st: st.mop_clean_tank,
    ),
    JonrSensorEntityDescription(
        key="active_clean_values",
        translation_key="active_clean_values",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.clean_values_raw or "[]",
        attrs_fn=lambda st: {"ids": st.active_clean_ids},
    ),
    JonrSensorEntityDescription(
        key="consumable_side_brush",
        translation_key="consumable_side_brush",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.consumables_remaining.get("sideBrush"),
    ),
    JonrSensorEntityDescription(
        key="consumable_roll_brush",
        translation_key="consumable_roll_brush",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.consumables_remaining.get("rollBrush"),
    ),
    JonrSensorEntityDescription(
        key="consumable_filter",
        translation_key="consumable_filter",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.consumables_remaining.get("filter"),
    ),
    JonrSensorEntityDescription(
        key="consumable_mop",
        translation_key="consumable_mop",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.consumables_remaining.get("mop"),
    ),
    JonrSensorEntityDescription(
        key="consumable_dustbag",
        translation_key="consumable_dustbag",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.consumables_remaining.get("dustbag"),
    ),
    JonrSensorEntityDescription(
        key="consumable_engine_sensor",
        translation_key="consumable_engine_sensor",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.consumables_remaining.get("engineSensor"),
    ),
    JonrSensorEntityDescription(
        key="consumable_mop_trough",
        translation_key="consumable_mop_trough",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: st.consumables_remaining.get("mopCleaningTrough"),
    ),
    JonrSensorEntityDescription(
        key="dnd_schedule",
        translation_key="dnd_schedule",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda st: (
            f"{st.disturb_config['startHour']:02d}:{st.disturb_config['startMin']:02d}"
            f"-{st.disturb_config['endHour']:02d}:{st.disturb_config['endMin']:02d}"
        ),
        attrs_fn=lambda st: {"raw_json": json.dumps(st.disturb_config)},
    ),
    JonrSensorEntityDescription(
        key="wifi_rssi",
        translation_key="wifi_rssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda st: st.rssi,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JonrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Jonr sensor entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        JonrSensorEntity(coordinator, desc) for desc in SENSOR_DESCRIPTIONS
    )


class JonrSensorEntity(JonrEntity, SensorEntity):
    """Sensor entity for Jonr robot and dock telemetry."""

    entity_description: JonrSensorEntityDescription

    def __init__(
        self,
        coordinator: JonrDataUpdateCoordinator,
        description: JonrSensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return sensor value."""
        return self.entity_description.value_fn(self.vacuum_state)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return optional sensor metadata attributes."""
        if self.entity_description.attrs_fn is not None:
            return self.entity_description.attrs_fn(self.vacuum_state)
        return None
