"""Switch platform for Jonr Vacuum."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JonrConfigEntry
from .coordinator import JonrDataUpdateCoordinator
from .entity import JonrEntity
from .spec import JonrAction, JonrState


@dataclass(frozen=True, kw_only=True)
class JonrSwitchEntityDescription(SwitchEntityDescription):
    """Describe a Jonr switch entity."""

    value_fn: Callable[[JonrState], bool]
    set_fn: Callable[[JonrDataUpdateCoordinator, bool], Awaitable[None]]


SWITCH_DESCRIPTIONS: tuple[JonrSwitchEntityDescription, ...] = (
    JonrSwitchEntityDescription(
        key="drying_switch",
        translation_key="drying_switch",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.drying_switch,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_DRYING_SWITCH, [on]),
    ),
    JonrSwitchEntityDescription(
        key="mop_augment",
        translation_key="mop_augment",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.mop_augment_switch,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_MOP_AUGMENT, [on]),
    ),
    JonrSwitchEntityDescription(
        key="auto_solution",
        translation_key="auto_solution",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.auto_solution_switch,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_AUTO_SOLUTION, [on]),
    ),
    JonrSwitchEntityDescription(
        key="disturb_switch",
        translation_key="disturb_switch",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.disturb_switch,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_DISTURB_SWITCH, [on]),
    ),
    JonrSwitchEntityDescription(
        key="break_clean_switch",
        translation_key="break_clean_switch",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.break_clean_switch,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_BREAK_SWITCH, [on]),
    ),
    JonrSwitchEntityDescription(
        key="child_lock",
        translation_key="child_lock",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.child_lock,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_CHILD_LOCK, [on]),
    ),
    JonrSwitchEntityDescription(
        key="carpet_boost",
        translation_key="carpet_boost",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.carpet_boost_switch,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_CARPET_BOOST, [on]),
    ),
    JonrSwitchEntityDescription(
        key="carpet_clean_twice",
        translation_key="carpet_clean_twice",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.carpet_clean_twice,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_CARPET_CLEAN_TWICE, [on]),
    ),
    JonrSwitchEntityDescription(
        key="carpet_clean_first",
        translation_key="carpet_clean_first",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.carpet_clean_first,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_CARPET_CLEAN_FIRST, [on]),
    ),
    JonrSwitchEntityDescription(
        key="save_map_switch",
        translation_key="save_map_switch",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.save_map_switch,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_SAVE_MAP_SWITCH, [on]),
    ),
    JonrSwitchEntityDescription(
        key="multifloor_switch",
        translation_key="multifloor_switch",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.multifloor_switch,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_MULTIFLOOR_SWITCH, [on]),
    ),
    JonrSwitchEntityDescription(
        key="erp_switch",
        translation_key="erp_switch",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda st: st.erp_switch,
        set_fn=lambda coord, on: coord.async_call_action(JonrAction.SET_ERP_SWITCH, [on]),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JonrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Jonr switch entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        JonrSwitchEntity(coordinator, desc) for desc in SWITCH_DESCRIPTIONS
    )


class JonrSwitchEntity(JonrEntity, SwitchEntity):
    """Switch entity for Jonr robot and dock settings."""

    entity_description: JonrSwitchEntityDescription

    def __init__(
        self,
        coordinator: JonrDataUpdateCoordinator,
        description: JonrSwitchEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        """Return switch state."""
        return self.entity_description.value_fn(self.vacuum_state)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable setting."""
        await self.entity_description.set_fn(self.coordinator, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable setting."""
        await self.entity_description.set_fn(self.coordinator, False)
