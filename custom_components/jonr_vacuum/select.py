"""Select platform for Jonr Vacuum."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JonrConfigEntry
from .coordinator import JonrDataUpdateCoordinator
from .entity import JonrEntity
from .spec import (
    CARPET_PREFER_TO_CODE,
    CLEAN_MODE_TO_CODE,
    DRYING_TIME_TO_CODE,
    DUST_FREQ_TO_CODE,
    FAN_MODE_TO_CODE,
    FINE_DRAG_TO_CODE,
    JonrAction,
    JonrState,
    MOP_WASH_FREQ_TO_CODE,
    MOP_WASH_TEMP_TO_CODE,
    WATER_MODE_TO_CODE,
)


@dataclass(frozen=True, kw_only=True)
class JonrSelectEntityDescription(SelectEntityDescription):
    """Describe a Jonr select entity."""

    value_fn: Callable[[JonrState], str | None]
    select_fn: Callable[[JonrDataUpdateCoordinator, str], Awaitable[None]]


SELECT_DESCRIPTIONS: tuple[JonrSelectEntityDescription, ...] = (
    JonrSelectEntityDescription(
        key="clean_mode",
        translation_key="clean_mode",
        options=list(CLEAN_MODE_TO_CODE),
        value_fn=lambda st: st.clean_mode,
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_CLEAN_MODE, [CLEAN_MODE_TO_CODE[opt]]
        ),
    ),
    JonrSelectEntityDescription(
        key="fan_mode",
        translation_key="fan_mode",
        options=list(FAN_MODE_TO_CODE),
        value_fn=lambda st: st.fan_mode,
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_FAN_MODE, [FAN_MODE_TO_CODE[opt]]
        ),
    ),
    JonrSelectEntityDescription(
        key="water_mode",
        translation_key="water_mode",
        options=list(WATER_MODE_TO_CODE),
        value_fn=lambda st: st.water_mode,
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_WATER_MODE, [WATER_MODE_TO_CODE[opt]]
        ),
    ),
    JonrSelectEntityDescription(
        key="clean_count",
        translation_key="clean_count",
        options=["1", "2"],
        value_fn=lambda st: str(st.clean_count),
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_CLEAN_COUNT, [int(opt)]
        ),
    ),
    JonrSelectEntityDescription(
        key="fine_drag",
        translation_key="fine_drag",
        options=list(FINE_DRAG_TO_CODE),
        value_fn=lambda st: st.fine_drag,
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_FINE_DRAG, [FINE_DRAG_TO_CODE[opt]]
        ),
    ),
    JonrSelectEntityDescription(
        key="carpet_prefer",
        translation_key="carpet_prefer",
        options=list(CARPET_PREFER_TO_CODE),
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.carpet_prefer,
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_CARPET_PREFER, [CARPET_PREFER_TO_CODE[opt]]
        ),
    ),
    JonrSelectEntityDescription(
        key="dust_collection_freq",
        translation_key="dust_collection_freq",
        options=list(DUST_FREQ_TO_CODE),
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.dust_collection_freq,
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_DUST_COLLECTION, [DUST_FREQ_TO_CODE[opt]]
        ),
    ),
    JonrSelectEntityDescription(
        key="mop_wash_freq",
        translation_key="mop_wash_freq",
        options=list(MOP_WASH_FREQ_TO_CODE),
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.mop_wash_freq,
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_MOP_WASH_FREQ, [MOP_WASH_FREQ_TO_CODE[opt]]
        ),
    ),
    JonrSelectEntityDescription(
        key="mop_wash_temp",
        translation_key="mop_wash_temp",
        options=list(MOP_WASH_TEMP_TO_CODE),
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.mop_wash_temp,
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_MOP_WASH_TEMP, [MOP_WASH_TEMP_TO_CODE[opt]]
        ),
    ),
    JonrSelectEntityDescription(
        key="drying_time",
        translation_key="drying_time",
        options=list(DRYING_TIME_TO_CODE),
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.drying_time,
        select_fn=lambda coord, opt: coord.async_call_action(
            JonrAction.SET_DRYING_TIME, [DRYING_TIME_TO_CODE[opt]]
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JonrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Jonr select entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        JonrSelectEntity(coordinator, desc) for desc in SELECT_DESCRIPTIONS
    )


class JonrSelectEntity(JonrEntity, SelectEntity):
    """Select entity for Jonr robot and base station parameters."""

    entity_description: JonrSelectEntityDescription

    def __init__(
        self,
        coordinator: JonrDataUpdateCoordinator,
        description: JonrSelectEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def current_option(self) -> str | None:
        """Return current option."""
        val = self.entity_description.value_fn(self.vacuum_state)
        return val if val in self.options else None

    async def async_select_option(self, option: str) -> None:
        """Set selected option via MIoT action."""
        await self.entity_description.select_fn(self.coordinator, option)
