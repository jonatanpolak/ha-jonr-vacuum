"""Button platform for Jonr Vacuum."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JonrConfigEntry
from .coordinator import JonrDataUpdateCoordinator
from .entity import JonrEntity
from .spec import JonrAction


@dataclass(frozen=True, kw_only=True)
class JonrButtonEntityDescription(ButtonEntityDescription):
    """Describe a Jonr button entity."""

    press_fn: Callable[[JonrDataUpdateCoordinator], Awaitable[None]]
    exists_fn: Callable[[JonrDataUpdateCoordinator], bool] = lambda _coord: True


BUTTON_DESCRIPTIONS: tuple[JonrButtonEntityDescription, ...] = (
    JonrButtonEntityDescription(
        key="stop_clean",
        translation_key="stop_clean",
        press_fn=lambda coord: coord.async_stop_clean(),
    ),
    JonrButtonEntityDescription(
        key="locate_robot",
        translation_key="locate_robot",
        press_fn=lambda coord: coord.async_locate(),
    ),
    JonrButtonEntityDescription(
        key="fast_building",
        translation_key="fast_building",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda coord: coord.async_fast_mapping(),
    ),
    JonrButtonEntityDescription(
        key="wash_mop",
        translation_key="wash_mop",
        press_fn=lambda coord: coord.async_call_action(JonrAction.SET_WASH_MOP, [True]),
    ),
    JonrButtonEntityDescription(
        key="dry_mop",
        translation_key="dry_mop",
        press_fn=lambda coord: coord.async_call_action(JonrAction.SET_DRY_MOP, [True]),
    ),
    JonrButtonEntityDescription(
        key="collect_dust",
        translation_key="collect_dust",
        press_fn=lambda coord: coord.async_call_action(JonrAction.SET_COLLECT_DUST, [True]),
    ),
    JonrButtonEntityDescription(
        key="refresh_map",
        translation_key="refresh_map",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda coord: coord.async_refresh_map(),
        exists_fn=lambda coord: coord.cloud_client is not None,
    ),
    JonrButtonEntityDescription(
        key="reset_roll_brush",
        translation_key="reset_roll_brush",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda coord: coord.async_reset_consumable("rollBrush"),
    ),
    JonrButtonEntityDescription(
        key="reset_side_brush",
        translation_key="reset_side_brush",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda coord: coord.async_reset_consumable("sideBrush"),
    ),
    JonrButtonEntityDescription(
        key="reset_filter",
        translation_key="reset_filter",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda coord: coord.async_reset_consumable("filter"),
    ),
    JonrButtonEntityDescription(
        key="reset_mop",
        translation_key="reset_mop",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda coord: coord.async_reset_consumable("mop"),
    ),
    JonrButtonEntityDescription(
        key="reset_dustbag",
        translation_key="reset_dustbag",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda coord: coord.async_reset_consumable("dustbag"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JonrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Jonr button entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        JonrButtonEntity(coordinator, desc)
        for desc in BUTTON_DESCRIPTIONS
        if desc.exists_fn(coordinator)
    )


class JonrButtonEntity(JonrEntity, ButtonEntity):
    """Button entity triggering Jonr MIoT actions or maintenance resets."""

    entity_description: JonrButtonEntityDescription

    def __init__(
        self,
        coordinator: JonrDataUpdateCoordinator,
        description: JonrButtonEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        """Execute button action."""
        await self.entity_description.press_fn(self.coordinator)
